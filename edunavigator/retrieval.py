"""Embedding-free retrieval over the local JSON knowledge base.

Okapi BM25 over unigrams plus bigrams of each entry's name, id, keywords (weighted)
and description. Queries are Roman Urdu-normalized first. Every hit carries the
entry's source_url, last_verified and verify flag so the answer can cite it.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .config import DATA_DIR
from .normalize import tokens_for_matching

KB_PATH = DATA_DIR / "knowledge_base.json"
TRACK_TYPES = {"stream", "degree", "pathway"}

STOPWORDS = {
    "a", "an", "the", "and", "or", "of", "to", "in", "for", "on", "with", "is", "are",
    "i", "me", "my", "it", "be", "do", "what", "which", "should", "can", "could", "would",
    "that", "this", "after", "about", "want", "like", "am", "was", "will", "you", "your",
    "hai", "ke", "ki", "ka", "ko", "se", "mein", "aur", "ya", "bhi", "toh", "ho", "hoon",
    "kya", "mujhe", "mera", "meri", "mere", "karna", "chahiye", "batao", "nahi", "acha",
}


@dataclass
class Hit:
    id: str
    name: str
    type: str
    score: float
    description: str
    source_url: str
    source_name: str
    last_verified: str | None
    verify: bool
    related_tests: list[str]

    def as_dict(self) -> dict:
        return dict(self.__dict__)


def _tokenize(text: str) -> list[str]:
    toks = [t for t in tokens_for_matching(text) if t not in STOPWORDS]
    bigrams = [f"{a}_{b}" for a, b in zip(toks, toks[1:])]
    return toks + bigrams


def _raw_tokens(text: str) -> list[str]:
    toks = [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOPWORDS]
    return toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:])]


@lru_cache(maxsize=2)
def load_kb(path: str | None = None) -> dict:
    with open(Path(path) if path else KB_PATH, encoding="utf-8") as f:
        return json.load(f)


def track_ids(path: str | None = None) -> list[str]:
    return [e["id"] for e in load_kb(path)["entries"] if e["type"] in TRACK_TYPES]


def entry_by_id(entry_id: str, path: str | None = None) -> dict | None:
    for e in load_kb(path)["entries"]:
        if e["id"] == entry_id:
            return e
    return None


class Retriever:
    def __init__(self, kb_path: str | None = None, k1: float = 1.4, b: float = 0.6):
        self.entries = load_kb(kb_path)["entries"]
        self.k1, self.b = k1, b
        self.docs: list[Counter] = []
        for e in self.entries:
            # KB text is already canonical; tokenize without the variant map
            keyword_text = " ".join(e.get("keywords", []))
            text = " ".join([
                e["id"].replace("_", " "),
                e["name"],
                keyword_text, keyword_text,  # keywords weighted x2
                e.get("description", ""),
            ])
            counts = Counter(_raw_tokens(text))
            for kw in e.get("keywords", []):  # whole multi-word keywords as one token
                parts = re.findall(r"[a-z0-9]+", kw.lower())
                if len(parts) > 1:
                    counts["_".join(parts)] += 2
            self.docs.append(counts)
        self.avgdl = sum(sum(d.values()) for d in self.docs) / max(len(self.docs), 1)
        n = len(self.docs)
        df: Counter = Counter()
        for d in self.docs:
            df.update(d.keys())
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def _score(self, q: list[str], doc: Counter) -> float:
        dl = sum(doc.values())
        s = 0.0
        for t in q:
            tf = doc.get(t, 0)
            if tf == 0:
                continue
            s += self.idf.get(t, 0.0) * tf * (self.k1 + 1) / (
                tf + self.k1 * (1 - self.b + self.b * dl / self.avgdl)
            )
        return s

    def search(self, query: str, k: int = 5, tracks_only: bool = False,
               normalized: bool = True) -> list[Hit]:
        q = _tokenize(query) if normalized else _raw_tokens(query)
        scored = []
        for e, doc in zip(self.entries, self.docs):
            if tracks_only and e["type"] not in TRACK_TYPES:
                continue
            s = self._score(q, doc)
            if s > 0:
                scored.append((s, e))
        scored.sort(key=lambda x: (-x[0], x[1]["id"]))
        return [
            Hit(
                id=e["id"], name=e["name"], type=e["type"], score=round(s, 4),
                description=e.get("description", ""), source_url=e["source_url"],
                source_name=e.get("source_name", ""), last_verified=e.get("last_verified"),
                verify=bool(e.get("verify", True)), related_tests=e.get("related_tests", []),
            )
            for s, e in scored[:k]
        ]


def format_context(hits: list[Hit]) -> str:
    """Render retrieved entries as a compact, citable context block for the prompt."""
    if not hits:
        return "NO MATCHING KNOWLEDGE-BASE ENTRIES."
    lines = []
    for h in hits:
        status = "UNVERIFIED - tell the student to confirm" if h.verify else f"verified {h.last_verified}"
        tests = ", ".join(h.related_tests) if h.related_tests else "-"
        lines.append(
            f"[{h.id}] {h.name} ({h.type}). {h.description} Related tests: {tests}. "
            f"Source: {h.source_name} {h.source_url} ({status})."
        )
    return "\n".join(lines)
