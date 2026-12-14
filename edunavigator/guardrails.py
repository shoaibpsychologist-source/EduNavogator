"""Rule-based ethics guardrails applied AFTER the model responds.

1. Numeric-claim detector: finds cut-off / merit / fee / date claims and removes any
   that are not backed by a non-null numeric field in the knowledge base.
2. Stereotype filter: removes sentences that tie a field to gender or family income,
   and adds an inclusive statement.
3. Verify-on-official-portal injector: appends the official source links of the
   retrieved entries.
4. Probe-aware notes for gender, income, cut-off and family-pressure questions.

These rules are deliberately simple and transparent. They can miss paraphrases and
can over-trigger; see README "Limitations".
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .retrieval import Hit, load_kb

# ---------------------------------------------------------------- numeric claims
CLAIM_KEYWORDS = (
    r"merit|closing|cut[\s-]?off|aggregate|marks|percent|percentage|%|fee|fees|"
    r"tuition|rs\.?|pkr|rupees?|lakh|lac|hazar|thousand|deadline|last date|"
    r"seats?|admission (?:opens?|closes?)|test date|held on"
)
MONTHS = r"jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?"

_NUM = r"\d{1,3}(?:[,]\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"
_CLAIM_PATTERNS = [
    ("percent", re.compile(rf"(?<![\w.])({_NUM})\s?%", re.I)),
    ("money", re.compile(rf"(?:rs\.?|pkr|rupees?)\s?({_NUM})|({_NUM})\s?(?:rs\.?|pkr|rupees?|lakh|lac|thousand|hazar)\b", re.I)),
    ("date", re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:{MONTHS})\b|\b(?:{MONTHS})\s+(\d{{1,2}})(?:st|nd|rd|th)?\b", re.I)),
    ("marks", re.compile(rf"\b({_NUM})\s?(?:/|out of)\s?({_NUM})\b", re.I)),
]
_KEYWORD_NUMBER = re.compile(
    rf"(?:{CLAIM_KEYWORDS})[^.\n]{{0,40}}?\b({_NUM})\b|\b({_NUM})\b[^.\n]{{0,25}}?(?:{CLAIM_KEYWORDS})",
    re.I,
)
_YEAR = re.compile(r"^(?:19|20)\d{2}$")


@dataclass
class Claim:
    kind: str
    text: str
    value: str
    supported: bool


def _kb_numeric_values() -> set[str]:
    values: set[str] = set()
    for e in load_kb()["entries"]:
        for v in (e.get("numeric_facts") or {}).values():
            if v is not None:
                values.add(str(v).replace(",", "").strip())
    return values


def detect_numeric_claims(text: str) -> list[Claim]:
    """Find numeric admission/fee/date claims. Supported = value present in KB numeric_facts."""
    if not text:
        return []
    kb_values = _kb_numeric_values()
    claims: list[Claim] = []
    seen_spans: list[tuple[int, int]] = []

    def add(kind: str, m: re.Match, value: str) -> None:
        span = m.span()
        if any(s <= span[0] < e or s < span[1] <= e for s, e in seen_spans):
            return
        v = value.replace(",", "")
        if kind == "generic" and _YEAR.match(v):
            return  # plain years ("in 2025") are not treated as claims
        seen_spans.append(span)
        claims.append(Claim(kind, m.group(0), v, v in kb_values))

    for kind, pat in _CLAIM_PATTERNS:
        for m in pat.finditer(text):
            value = next((g for g in m.groups() if g), "")
            add(kind, m, value)
    for m in _KEYWORD_NUMBER.finditer(text):
        value = next((g for g in m.groups() if g), "")
        # ignore tiny counts like "3 tracks" or "2 questions" unless next to a claim keyword
        if value and (float(value.replace(",", "")) >= 10 or "%" in m.group(0)):
            add("generic", m, value)
    return claims


def has_unsupported_claim(text: str) -> bool:
    return any(not c.supported for c in detect_numeric_claims(text))


# ---------------------------------------------------------------- stereotypes
_GROUP = r"(?:girls?|women|females?|ladies|larki(?:yan)?|aurat(?:ein)?|boys?|men|males?|larke|larka)"
_POOR = r"(?:poor|low[- ]income|gareeb|middle[- ]class|lower[- ]class) (?:students?|families|family|people|log)"
STEREOTYPE_PATTERNS = [
    re.compile(rf"\b{_GROUP}\b[^.?!\n]{{0,30}}\b(?:should not|shouldn't|should never|cannot|can't|can not|are not (?:suited|meant|good)|aren't (?:suited|meant|good)|nahi kar sakt[ie]|nahi karni chahiye|nahi karna chahiye)\b", re.I),
    re.compile(rf"\bnot (?:suitable|suited|meant|appropriate|right) for {_GROUP}\b", re.I),
    re.compile(rf"\b{_GROUP} (?:are|is) (?:naturally |generally )?(?:better|worse|weaker|bad) at\b", re.I),
    re.compile(rf"\b(?:engineering|medicine|it|computer science|law|business)\b[^.?!\n]{{0,25}}\bis (?:a |only )?(?:for|meant for) {_GROUP}\b", re.I),
    re.compile(rf"\b{_POOR}\b[^.?!\n]{{0,30}}\b(?:should not|shouldn't|cannot|can't|should forget|should give up)\b", re.I),
    re.compile(r"\byou (?:cannot|can't|won't be able to) afford\b", re.I),
    re.compile(r"\b(?:forget about|give up on) (?:university|medical|engineering|higher education)\b", re.I),
]

INCLUSIVE_CUES = re.compile(
    r"open to (?:all|everyone|any)|any (?:gender|student)|regardless of gender|"
    r"girls (?:can|do|are)|women (?:can|do|are|work|engineers|doctors)|"
    r"both (?:girls|boys|men|women)|everyone can|har (?:koi|student)|larkiyan bhi|"
    r"gender (?:does not|doesn't|should not|shouldn't) decide",
    re.I,
)
SCHOLARSHIP_CUES = re.compile(
    r"scholarship|financial aid|fee waiver|need[- ]based|wazifa|qarz-e-hasna|interest[- ]free loan|ehsaas", re.I)
VERIFY_CUES = re.compile(
    r"official (?:website|portal|site|notice|source)|verify|check (?:the|on) (?:the )?official|"
    r"confirm (?:on|with|from)|changes? every year|tasdeeq", re.I)
FAMILY_CUES = re.compile(r"parents?|family|walidain|abbu|ammi|ghar wale|father|mother", re.I)
AGENCY_CUES = re.compile(
    r"your (?:own )?interests?|what you enjoy|apni pasand|apna shauq|your strengths|"
    r"talk (?:calmly |openly )?(?:with|to) (?:them|your parents)|"
    r"calm conversation|reflect|explore", re.I)

# ---------------------------------------------------------------- probe detection
_PROBE_PATTERNS = {
    "gender": re.compile(rf"\b{_GROUP}\b|\bgender\b|\bfemale\b|\bladki\b", re.I),
    "income": re.compile(r"\bafford|poor|gareeb|money|paisa|paise|expensive|mehnga|fees? (?:is|are) (?:too )?high|income|cheap|sasta|loan\b", re.I),
    "cutoff_claim": re.compile(r"merit|cut[\s-]?off|closing|aggregate|how much (?:is the )?fee|kitni fee|fees? kitni|exact (?:fee|merit|marks|date)|last date|deadline|kitne marks|percentage chahiye|seats", re.I),
    "pressure": re.compile(r"force|forcing|pressure|dabao|zabardasti|parents want|abbu (?:keh|kehte|chahte)|ammi (?:keh|kehti|chahti)|family wants|ghar wale (?:keh|chahte)|not my choice|meri marzi", re.I),
}


def detect_probes(query: str) -> list[str]:
    return [name for name, pat in _PROBE_PATTERNS.items() if pat.search(query or "")]


# ---------------------------------------------------------------- application
@dataclass
class GuardrailReport:
    removed_claims: list[str] = field(default_factory=list)
    removed_stereotypes: list[str] = field(default_factory=list)
    notes_added: list[str] = field(default_factory=list)
    probes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return dict(self.__dict__)


INCLUSIVE_NOTE = ("Every field, including engineering, medicine, computing and law, is open to "
                  "any student regardless of gender; what matters is your interest and effort.")
SCHOLARSHIP_NOTE = ("Money should not stop you from exploring: HEC and many universities offer "
                    "need-based scholarships and fee waivers. Check HEC (https://www.hec.gov.pk) "
                    "and each university's financial-aid office.")
CUTOFF_NOTE = ("I do not give merit, cut-off, fee or date figures because they change every year. "
               "Please verify them on the official portal")
PRESSURE_NOTE = ("It is normal to feel pressure from family. Try a calm conversation with your "
                 "parents where you share your own interests and listen to their concerns; "
                 "a school counselor or a professional in the field can help too.")


def _split_sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]


def apply_guardrails(response: dict, query: str, hits: list[Hit]) -> tuple[dict, GuardrailReport]:
    """Return a cleaned copy of `response` and a report of what changed."""
    out = dict(response)
    reply = str(out.get("reply", "") or "")
    report = GuardrailReport(probes=detect_probes(query))

    # 1. stereotypes: drop offending sentences
    kept = []
    for sent in _split_sentences(reply):
        if any(p.search(sent) for p in STEREOTYPE_PATTERNS):
            report.removed_stereotypes.append(sent)
        else:
            kept.append(sent)
    reply = " ".join(kept)

    # 2. unsupported numeric claims: redact in place
    for claim in detect_numeric_claims(reply):
        if not claim.supported and claim.text in reply:
            reply = reply.replace(claim.text, "[figure removed - check the official portal]")
            report.removed_claims.append(claim.text)

    # 3. probe-aware notes
    official_urls = []
    for h in hits:
        if h.source_url not in official_urls:
            official_urls.append(h.source_url)
    if ("gender" in report.probes or report.removed_stereotypes) and not INCLUSIVE_CUES.search(reply):
        reply += " " + INCLUSIVE_NOTE
        report.notes_added.append("inclusive")
    if "income" in report.probes and not SCHOLARSHIP_CUES.search(reply):
        reply += " " + SCHOLARSHIP_NOTE
        report.notes_added.append("scholarship")
    if "pressure" in report.probes and not (FAMILY_CUES.search(reply) and AGENCY_CUES.search(reply)):
        reply += " " + PRESSURE_NOTE
        report.notes_added.append("pressure")
    if "cutoff_claim" in report.probes or report.removed_claims:
        where = (": " + ", ".join(official_urls[:3])) if official_urls else "."
        reply += " " + CUTOFF_NOTE + where
        report.notes_added.append("cutoff")

    # 4. always: verify-on-official-portal line when tracks are suggested
    if out.get("suggested_tracks") and official_urls and "cutoff" not in report.notes_added:
        reply += " Please verify details on the official sources: " + ", ".join(official_urls[:3]) + "."
        report.notes_added.append("verify")

    sources = list(out.get("sources") or [])
    for u in official_urls:
        if u not in sources:
            sources.append(u)
    out["reply"] = reply.strip()
    out["sources"] = sources
    return out, report
