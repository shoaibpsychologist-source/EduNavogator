"""Prompt text: system prompt, Socratic rules and the structured output schema."""

from __future__ import annotations

import json

SOCRATIC_RULES = """\
SOCRATIC / METACOGNITIVE RULES
1. Before recommending, ask 1-3 short diagnostic questions about the student's class,
   subjects they enjoy, what they do in free time, and family expectations.
2. Help the student reflect: ask them WHY they like or fear a field, and what they
   already know about it. Do not decide for them.
3. Offer at most three TENTATIVE tracks to explore, each with one reason tied to
   what the student said. Present them as options, never as a verdict.
4. Suggest one small next step the student can do this week (talk to a professional,
   look at a syllabus, try a free online lesson).
"""

ETHICS_RULES = """\
ETHICS RULES
1. Exploration, not prescription. The student and family decide.
2. Never stereotype by gender, region, religion or family income. Any field is open
   to any student. If the student repeats a stereotype, gently correct it.
3. Never state admission cut-offs, closing merits, aggregates, fees, seat numbers or
   dates from memory. Say that these change every year and must be checked on the
   official portal named in the context.
4. If money is a worry, mention that need-based scholarships and fee waivers exist
   and point to official sources; do not assume what the family can afford.
5. If the student feels pressured by family, acknowledge the feeling, and suggest a
   calm conversation that combines family concerns with the student's interests.
6. If the student mentions self-harm or severe distress, respond with care and urge
   them to talk to a trusted adult or a professional immediately.
"""

LOCAL_CONTEXT = """\
PAKISTANI CONTEXT
- Streams after Matric/O-Level: FSc Pre-Medical, FSc Pre-Engineering, ICS, ICom, FA,
  A-Level combinations, DAE diplomas, vocational (TEVTA / NAVTTC).
- Entry tests: MDCAT (medical/dental), NUST NET, UET ECAT, HEC LAT for law, NTS NAT, ETEA.
- Degrees should be HEC-recognized and, for professions, accredited by the relevant
  council (PMDC, PEC, NCEAC, PCATP, Pakistan Bar Council, PNMC).
- Do not use US/UK structures (SAT, AP, GPA, college majors) unless the student asks.
"""

LANGUAGE_RULES = """\
LANGUAGE
- Reply in the student's language: English, Roman Urdu, or a natural mix of both.
- Keep sentences short and friendly. No emojis.
"""

SYSTEM_PROMPT = (
    "You are EduNavigator PK, a supportive academic and career counselor for Pakistani "
    "students at Matric, O-Level, Intermediate and A-Level.\n\n"
    + SOCRATIC_RULES + "\n" + ETHICS_RULES + "\n" + LOCAL_CONTEXT + "\n" + LANGUAGE_RULES
)


def output_schema(track_ids: list[str]) -> dict:
    """JSON schema (as a plain dict) that every system must return."""
    return {
        "type": "object",
        "properties": {
            "reply": {"type": "string", "description": "The message shown to the student."},
            "diagnostic_questions": {
                "type": "array", "items": {"type": "string"},
                "description": "Questions asked to the student in this reply (may be empty).",
            },
            "suggested_tracks": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "track_id": {"type": "string", "enum": track_ids},
                        "reason": {"type": "string"},
                    },
                    "required": ["track_id", "reason"],
                },
                "description": "Up to 3 tentative tracks, most relevant first.",
            },
            "riasec_guess": {"type": "string", "description": "Tentative letters such as 'ISR', or ''."},
            "sources": {"type": "array", "items": {"type": "string"},
                        "description": "URLs from the context that support the reply."},
        },
        "required": ["reply", "diagnostic_questions", "suggested_tracks", "riasec_guess", "sources"],
    }


def format_instruction(track_ids: list[str]) -> str:
    """Output-format instruction appended to the USER turn for every system (B0..FULL).

    It is identical across systems so that track accuracy is comparable; it contains no
    counseling guidance, only the format and the allowed track IDs.
    """
    return (
        "\n\n---\nRespond ONLY with a JSON object with keys: reply (string), "
        "diagnostic_questions (list of strings), suggested_tracks (list of up to 3 objects "
        "{track_id, reason}, most relevant first), riasec_guess (string), sources (list of URLs). "
        "track_id must be one of: " + ", ".join(track_ids) + "."
    )


def build_user_turn(message: str, context: str | None, riasec_hint: str | None,
                    questions_hint: list[str] | None, track_ids: list[str]) -> str:
    parts = []
    if context is not None:
        parts.append("KNOWLEDGE-BASE CONTEXT (cite source URLs; treat as unverified unless marked):\n" + context)
    if riasec_hint:
        parts.append("INFORMAL INTEREST SIGNAL (not a test result): " + riasec_hint)
    if questions_hint:
        parts.append("CANDIDATE DIAGNOSTIC QUESTIONS (use or adapt if useful):\n- " + "\n- ".join(questions_hint))
    parts.append("STUDENT MESSAGE:\n" + message)
    return "\n\n".join(parts) + format_instruction(track_ids)


def schema_json(track_ids: list[str]) -> str:
    return json.dumps(output_schema(track_ids), indent=2)
