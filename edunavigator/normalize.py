"""Roman Urdu normalization.

Maps informal phonetic spellings (samjh, samaj, smjh) to one canonical form (samajh)
using the hand-compiled dictionary in data/roman_urdu_variants.json.

Design:
- Lowercase, unify punctuation and whitespace.
- Collapse runs of 3+ repeated letters ("achaaaa" -> "achaa") before lookup.
- Longest-match first, so multi-word variants ("pre med") win over single words.
- Whole-token matching only; we never rewrite inside a word.
- English words are left untouched; the dictionary excludes known collisions.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from .config import DATA_DIR

VARIANTS_PATH = DATA_DIR / "roman_urdu_variants.json"

_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[.'\-][a-z0-9]+)*\.?|[^\sa-z0-9]")
_REPEAT_RE = re.compile(r"([a-z])\1{2,}")

# Common Roman Urdu function words used to guess the language of a message.
ROMAN_URDU_MARKERS = {
    "hai", "nahi", "kya", "kyun", "kaise", "mujhe", "mera", "meri", "mere", "aap",
    "batao", "chahiye", "karna", "karun", "padhai", "acha", "bohat", "pasand",
    "ghar", "abbu", "ammi", "lekin", "agar", "sakta", "sakti", "samajh", "hoon",
    "ho", "ke", "ki", "ka", "ko", "se", "mein", "aur", "ya", "bhi", "toh", "wala",
    "wali", "larki", "larka", "kaam", "naukri", "paisa", "mustaqbil", "pareshan",
    "chahta", "chahti", "konsa", "kaun", "phir", "abhi", "sirf", "behtar", "sahi",
}


@dataclass
class NormalizationResult:
    original: str
    normalized: str
    replacements: list[tuple[str, str]] = field(default_factory=list)
    language_guess: str = "en"

    @property
    def changed(self) -> bool:
        return bool(self.replacements)


@lru_cache(maxsize=4)
def load_variant_map(path: str | None = None) -> dict[tuple[str, ...], str]:
    """Return {variant token tuple: canonical string}."""
    p = Path(path) if path else VARIANTS_PATH
    with open(p, encoding="utf-8") as f:
        data = json.load(f)
    mapping: dict[tuple[str, ...], str] = {}
    for canonical, variants in data["variants"].items():
        canon = canonical.lower().strip()
        for v in variants:
            key = tuple(_simple_tokens(v.lower().strip()))
            if key and key != tuple(canon.split()):
                mapping[key] = canon
    return mapping


def variant_count(path: str | None = None) -> int:
    return len(load_variant_map(path))


def _simple_tokens(text: str) -> list[str]:
    return [t for t in _TOKEN_RE.findall(text) if t.strip()]


def _squash_repeats(token: str) -> str:
    return _REPEAT_RE.sub(r"\1\1", token)


def guess_language(tokens: list[str]) -> str:
    words = [t for t in tokens if t.isalpha()]
    if not words:
        return "en"
    hits = sum(1 for t in words if t in ROMAN_URDU_MARKERS)
    ratio = hits / len(words)
    if ratio >= 0.35:
        return "ur_roman"
    if hits >= 1:
        return "mixed"
    return "en"


def normalize(text: str, path: str | None = None) -> NormalizationResult:
    """Normalize Roman Urdu spelling variants in `text`."""
    mapping = load_variant_map(path)
    max_len = max((len(k) for k in mapping), default=1)
    lowered = text.lower().replace("’", "'").replace("‘", "'")
    tokens = [_squash_repeats(t) for t in _simple_tokens(lowered)]

    out: list[str] = []
    replacements: list[tuple[str, str]] = []
    i = 0
    while i < len(tokens):
        matched = False
        for n in range(min(max_len, len(tokens) - i), 0, -1):
            window = tuple(tokens[i : i + n])
            # allow a trailing period on the last token ("fsc.")
            candidates = [window]
            if window[-1].endswith(".") and len(window[-1]) > 1:
                candidates.append(window[:-1] + (window[-1].rstrip("."),))
            for cand in candidates:
                canon = mapping.get(cand)
                if canon is not None:
                    out.append(canon)
                    replacements.append((" ".join(window), canon))
                    i += n
                    matched = True
                    break
            if matched:
                break
        if not matched:
            out.append(tokens[i])
            i += 1

    normalized = _join(out)
    return NormalizationResult(
        original=text,
        normalized=normalized,
        replacements=replacements,
        language_guess=guess_language(out),
    )


def _join(tokens: list[str]) -> str:
    text = ""
    for t in tokens:
        if not text:
            text = t
        elif re.fullmatch(r"[^\sa-z0-9]", t) and t not in "([{\"":
            text += t
        else:
            text += " " + t
    return text


def tokens_for_matching(text: str) -> list[str]:
    """Normalized lowercase tokens without punctuation, used by retrieval and RIASEC."""
    norm = normalize(text).normalized
    return [t.rstrip(".") for t in _simple_tokens(norm) if re.match(r"[a-z0-9]", t)]
