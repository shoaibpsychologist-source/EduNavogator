"""Informal Holland RIASEC trait inference from conversation text.

This is NOT a validated psychometric instrument. It counts interest cues
(English and normalized Roman Urdu) in what the student says and turns them into
a tentative three-letter code that steers the follow-up questions. The scores
are shown to the student as exploration hints only.

Holland, J. L. (1997). Making Vocational Choices (3rd ed.). PAR.
"""

from __future__ import annotations

from dataclasses import dataclass

from .normalize import tokens_for_matching

DIMENSIONS = {
    "R": "Realistic (hands-on, machines, outdoors)",
    "I": "Investigative (science, analysis, research)",
    "A": "Artistic (creative, writing, design)",
    "S": "Social (helping, teaching, caring)",
    "E": "Enterprising (leading, persuading, business)",
    "C": "Conventional (organizing, numbers, records)",
}

# Cue words: English plus canonical Roman Urdu forms (after normalize.py).
LEXICON: dict[str, set[str]] = {
    "R": {"machines", "machine", "repair", "fix", "build", "building", "tools", "hands",
          "haath", "workshop", "electrical", "mechanical", "civil", "cars", "bike", "farm",
          "farming", "kheti", "zameen", "outdoors", "sports", "army", "fauj", "electrician",
          "welding", "hardware", "engineering", "injinear", "construction", "janwar", "animals"},
    "I": {"science", "biology", "chemistry", "physics", "maths", "research", "experiment",
          "lab", "analyse", "analyze", "why", "kyun", "curious", "space", "data", "puzzles",
          "logic", "medical", "dakter", "doctor", "computer", "programming", "coding",
          "ai", "problem", "solve", "solving", "theory", "investigate"},
    "A": {"drawing", "painting", "art", "design", "creative", "writing", "likhna", "poetry",
          "shayari", "stories", "kahani", "music", "film", "video", "photography", "fashion",
          "sketch", "imagination", "content", "youtube", "animation", "acting", "novels"},
    "S": {"help", "helping", "people", "log", "teach", "teaching", "ustad", "parhana",
          "care", "khidmat", "patients", "children", "bachay", "counseling", "counselling",
          "volunteer", "community", "nurse", "nursing", "psychology", "friends", "dost",
          "listen", "society"},
    "E": {"business", "karobar", "lead", "leader", "leadership", "manage", "manager",
          "sell", "sales", "marketing", "debate", "bahas", "argue", "politics", "siyasat",
          "entrepreneur", "startup", "dukaan", "money", "paisa", "officer", "afsar", "css",
          "law", "wakeel", "persuade", "influence"},
    "C": {"accounting", "accounts", "hisaab", "numbers", "organize", "organise", "records",
          "office", "bank", "banking", "finance", "tax", "audit", "excel", "files",
          "planning", "neat", "rules", "commerce", "statistics", "data", "routine"},
}

# Pakistan-adapted diagnostic questions, one or two per dimension.
DIAGNOSTIC_QUESTIONS: dict[str, list[str]] = {
    "R": ["When something breaks at home (a fan, a bike, a phone), do you like fixing it yourself?",
          "Would you enjoy work in a workshop, on a site or on a farm more than at a desk?"],
    "I": ["Which subject makes you ask 'kyun?' the most - Biology, Physics, Chemistry or Maths?",
          "Do you enjoy solving a hard question on your own, even if it takes long?"],
    "A": ["Do you draw, write, design, make videos or create anything in your free time?",
          "Would you like a job where you create something new rather than follow fixed steps?"],
    "S": ["Do friends or cousins come to you for help with studies or problems?",
          "Would teaching, caring for patients or counselling people feel rewarding to you?"],
    "E": ["Do you enjoy leading a group project, a debate or helping with a family business?",
          "Does persuading people or selling an idea excite you?"],
    "C": ["Do you like keeping accounts, organizing records or planning things step by step?",
          "Do you feel comfortable with numbers and careful, detailed work?"],
}

GENERAL_QUESTIONS = [
    "Which class are you in right now (Matric, O-Level, Intermediate or A-Level), and which group or subjects?",
    "Which two subjects do you enjoy most, and which do you find hardest?",
    "What do you enjoy doing when nobody is asking you to study?",
    "What do your parents expect, and how do you feel about that yourself?",
]


@dataclass
class RiasecProfile:
    scores: dict[str, float]
    evidence: dict[str, list[str]]

    @property
    def total_cues(self) -> int:
        return sum(len(v) for v in self.evidence.values())

    @property
    def code(self) -> str:
        """Top-3 letters, or '' when there is not enough evidence yet."""
        if self.total_cues < 2:
            return ""
        ranked = sorted(self.scores.items(), key=lambda kv: (-kv[1], "RIASEC".index(kv[0])))
        return "".join(k for k, v in ranked[:3] if v > 0)

    def weakest_dimensions(self, n: int = 2) -> list[str]:
        ranked = sorted(self.scores.items(), key=lambda kv: (kv[1], "RIASEC".index(kv[0])))
        return [k for k, _ in ranked[:n]]


def score_text(texts: list[str] | str) -> RiasecProfile:
    if isinstance(texts, str):
        texts = [texts]
    scores = {d: 0.0 for d in "RIASEC"}
    evidence: dict[str, list[str]] = {d: [] for d in "RIASEC"}
    for text in texts:
        for tok in tokens_for_matching(text):
            for dim, words in LEXICON.items():
                if tok in words:
                    scores[dim] += 1.0
                    evidence[dim].append(tok)
    total = sum(scores.values())
    if total > 0:
        scores = {d: round(v / total, 3) for d, v in scores.items()}
    return RiasecProfile(scores=scores, evidence=evidence)


def next_questions(profile: RiasecProfile, asked: set[str] | None = None, n: int = 2) -> list[str]:
    """Pick diagnostic questions that probe what we know least about."""
    asked = asked or set()
    pool: list[str] = []
    if profile.total_cues < 2:
        pool.extend(GENERAL_QUESTIONS)
    for dim in profile.weakest_dimensions(3):
        pool.extend(DIAGNOSTIC_QUESTIONS[dim])
    out = [q for q in pool if q not in asked]
    return out[:n]


def describe(profile: RiasecProfile) -> str:
    if not profile.code:
        return "Not enough information yet for even a tentative interest pattern."
    names = [DIMENSIONS[c].split(" (")[0] for c in profile.code]
    return "Tentative interest pattern (informal, not a test): " + ", ".join(names)
