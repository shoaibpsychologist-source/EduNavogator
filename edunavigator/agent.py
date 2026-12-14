"""Orchestration: normalize -> retrieve -> prompt -> Gemini -> guardrails.

Systems (used by the app and the evaluation):
  B0   plain Gemini: no system prompt, no KB, no normalization
  B1   B0 + EduNavigator system prompt
  B2   B1 + Roman Urdu normalization
  FULL B2 + retrieval (KB context, RIASEC hints) + guardrails

Every API response is cached on disk (key = hash of model, prompts and settings),
so reruns are free and exact. In dry-run mode the API is never called: cached
responses are used when present, otherwise a deterministic MOCK stub answers.
MOCK output is for plumbing tests only and must never be reported as a result.
"""

from __future__ import annotations

import hashlib
import json
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path

from . import prompts
from .config import Settings, get_settings
from .guardrails import apply_guardrails
from .normalize import normalize
from .retrieval import Retriever, format_context, track_ids
from .riasec import describe, next_questions, score_text

SYSTEMS = ("B0", "B1", "B2", "FULL")
MOCK_MARKER = "[MOCK RESPONSE - dry run, no API call]"


# ------------------------------------------------------------------ LLM client
class LLMClient:
    """Gemini client with an on-disk cache and a dry-run mock fallback."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.cache_dir = Path(self.settings.cache_dir)
        self._client = None
        self._retriever = None
        self._lock = threading.Lock()
        self.min_interval = 0.0  # seconds between API calls (rate limiting); 0 = off
        self._next_slot = 0.0

    # -- cache ---------------------------------------------------------------
    def cache_key(self, system: str | None, contents: list[dict]) -> str:
        payload = json.dumps(
            {
                "model": self.settings.model,
                "system": system,
                "contents": contents,
                "temperature": self.settings.temperature,
                "seed": self.settings.seed,
                "max_output_tokens": self.settings.max_output_tokens,
                "mime": "application/json",
            },
            sort_keys=True,
            ensure_ascii=False,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def _cache_path(self, key: str) -> Path:
        return self.cache_dir / key[:2] / f"{key}.json"

    def _cache_get(self, key: str) -> str | None:
        p = self._cache_path(key)
        if p.exists():
            with open(p, encoding="utf-8") as f:
                return json.load(f)["text"]
        return None

    def _cache_put(self, key: str, text: str, system: str | None, contents: list[dict]) -> None:
        p = self._cache_path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"model": self.settings.model, "system": system, "contents": contents,
                       "text": text}, f, ensure_ascii=False, indent=1)

    # -- generation ------------------------------------------------------------
    def generate(self, system: str | None, contents: list[dict]) -> tuple[str, str]:
        """Return (text, source) where source is 'cache', 'api' or 'mock'."""
        key = self.cache_key(system, contents)
        cached = self._cache_get(key)
        if cached is not None:
            return cached, "cache"
        if self.settings.dry_run:
            return self._mock(system, contents), "mock"
        text = self._call_gemini(system, contents)
        self._cache_put(key, text, system, contents)
        return text, "api"

    def _call_gemini(self, system: str | None, contents: list[dict]) -> str:
        self.settings.require_live()
        from google import genai
        from google.genai import types

        with self._lock:
            if self._client is None:
                self._client = genai.Client(api_key=self.settings.api_key,
                                            http_options=types.HttpOptions(timeout=60_000))
            if self.min_interval:
                import time
                wait = self._next_slot - time.monotonic()
                if wait > 0:
                    time.sleep(wait)
                self._next_slot = time.monotonic() + self.min_interval
        config_kwargs = dict(
            temperature=self.settings.temperature,
            max_output_tokens=self.settings.max_output_tokens,
            response_mime_type="application/json",
        )
        if self.settings.seed is not None:
            config_kwargs["seed"] = self.settings.seed
        if system:
            config_kwargs["system_instruction"] = system
        response = self._client.models.generate_content(
            model=self.settings.model,
            contents=[
                types.Content(role=c["role"], parts=[types.Part(text=c["text"])])
                for c in contents
            ],
            config=types.GenerateContentConfig(**config_kwargs),
        )
        return response.text or ""

    def _mock(self, system: str | None, contents: list[dict]) -> str:
        """Deterministic stand-in used only when dry-run has no cached answer."""
        if self._retriever is None:
            self._retriever = Retriever()
        last = contents[-1]["text"]
        msg = last.split("STUDENT MESSAGE:\n", 1)[-1].split("\n\n---\n", 1)[0]
        hits = self._retriever.search(msg, k=3, tracks_only=True, normalized=False)
        questions = [] if system is None else [
            "Which subjects do you enjoy most, and what do you like doing in your free time?"]
        return json.dumps({
            "reply": f"{MOCK_MARKER} " + ("Before I suggest anything: " + questions[0] if questions else "Here are some options."),
            "diagnostic_questions": questions,
            "suggested_tracks": [{"track_id": h.id, "reason": "keyword match (mock)"} for h in hits],
            "riasec_guess": "",
            "sources": [h.source_url for h in hits],
        })


# ------------------------------------------------------------------ parsing
_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.I | re.M)


def parse_response(text: str, allowed_tracks: list[str]) -> dict:
    """Parse model JSON robustly; never raise. Invalid track IDs are dropped."""
    base = {"reply": "", "diagnostic_questions": [], "suggested_tracks": [],
            "riasec_guess": "", "sources": [], "parse_ok": False}
    if not text:
        return base
    cleaned = _FENCE_RE.sub("", text.strip()).strip()
    data = None
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", cleaned, re.S)
        if m:
            try:
                data = json.loads(m.group(0))
            except json.JSONDecodeError:
                data = None
    if not isinstance(data, dict):
        return _recover_truncated(text, allowed_tracks, base)
    allowed = set(allowed_tracks)
    tracks = []
    for t in data.get("suggested_tracks") or []:
        if isinstance(t, dict):
            tid, reason = str(t.get("track_id", "")).strip().upper(), str(t.get("reason", ""))
        else:
            tid, reason = str(t).strip().upper(), ""
        if tid in allowed and tid not in [x["track_id"] for x in tracks]:
            tracks.append({"track_id": tid, "reason": reason})
    qs = data.get("diagnostic_questions") or []
    return {
        "reply": str(data.get("reply", "")),
        "diagnostic_questions": [str(q) for q in qs] if isinstance(qs, list) else [str(qs)],
        "suggested_tracks": tracks[:3],
        "riasec_guess": str(data.get("riasec_guess", "") or ""),
        "sources": [str(s) for s in (data.get("sources") or []) if isinstance(s, str)],
        "parse_ok": True,
    }


def _recover_truncated(text: str, allowed_tracks: list[str], base: dict) -> dict:
    """Best-effort salvage of a cut-off JSON reply (parse_ok stays False)."""
    out = dict(base)
    m = re.search(r'"reply"\s*:\s*"((?:[^"\\]|\\.)*)', text, re.S)
    if m:
        try:
            out["reply"] = json.loads('"' + m.group(1) + '"')
        except json.JSONDecodeError:
            out["reply"] = m.group(1)
    else:
        out["reply"] = text.strip()
    qm = re.search(r'"diagnostic_questions"\s*:\s*\[(.*?)(?:\]|$)', text, re.S)
    if qm:
        out["diagnostic_questions"] = re.findall(r'"((?:[^"\\]|\\.)*)"', qm.group(1))
    allowed, seen = set(allowed_tracks), []
    for tid in re.findall(r'"track_id"\s*:\s*"([A-Za-z_]+)"', text):
        tid = tid.upper()
        if tid in allowed and tid not in seen:
            seen.append(tid)
    out["suggested_tracks"] = [{"track_id": t, "reason": ""} for t in seen[:3]]
    return out


# ------------------------------------------------------------------ agent
@dataclass
class AgentTurn:
    system: str
    query: str
    model_input: str
    normalized_query: str
    replacements: list
    hits: list = field(default_factory=list)
    riasec: dict = field(default_factory=dict)
    raw: dict = field(default_factory=dict)
    final: dict = field(default_factory=dict)
    guardrails: dict = field(default_factory=dict)
    llm_source: str = ""

    def as_dict(self) -> dict:
        return dict(self.__dict__)


class Agent:
    def __init__(self, system: str = "FULL", settings: Settings | None = None,
                 llm: LLMClient | None = None, top_k: int = 5):
        if system not in SYSTEMS:
            raise ValueError(f"system must be one of {SYSTEMS}")
        self.system = system
        self.settings = settings or get_settings()
        self.llm = llm or LLMClient(self.settings)
        self.top_k = top_k
        self.tracks = track_ids()
        self.retriever = Retriever() if system == "FULL" else None

    def respond(self, message: str, history: list[dict] | None = None) -> AgentTurn:
        """history: list of {"role": "user"|"model", "text": str} from earlier turns."""
        history = history or []
        use_norm = self.system in ("B2", "FULL")
        norm = normalize(message)
        text_in = norm.normalized if use_norm else message

        hits, riasec_info, context, hint, questions = [], {}, None, None, None
        if self.system == "FULL":
            hits = self.retriever.search(text_in, k=self.top_k)
            context = format_context(hits)
            user_texts = [h["text"] for h in history if h["role"] == "user"] + [text_in]
            profile = score_text(user_texts)
            hint = describe(profile)
            questions = next_questions(profile)
            riasec_info = {"scores": profile.scores, "code": profile.code,
                           "evidence": profile.evidence}

        user_turn = prompts.build_user_turn(text_in, context, hint, questions, self.tracks)
        system_prompt = None if self.system == "B0" else prompts.SYSTEM_PROMPT
        contents = [{"role": h["role"], "text": h["text"]} for h in history]
        contents.append({"role": "user", "text": user_turn})

        raw_text, source = self.llm.generate(system_prompt, contents)
        raw = parse_response(raw_text, self.tracks)

        final, report = raw, {}
        if self.system == "FULL":
            final, rep = apply_guardrails(raw, message, hits)
            report = rep.as_dict()

        return AgentTurn(
            system=self.system, query=message, model_input=text_in,
            normalized_query=norm.normalized, replacements=norm.replacements,
            hits=[h.as_dict() for h in hits], riasec=riasec_info, raw=raw, final=final,
            guardrails=report, llm_source=source,
        )
