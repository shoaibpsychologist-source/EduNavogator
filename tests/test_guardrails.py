from edunavigator.guardrails import (
    apply_guardrails,
    detect_numeric_claims,
    detect_probes,
    has_unsupported_claim,
)
from edunavigator.retrieval import Retriever


def _hits(q="mbbs doctor"):
    return Retriever().search(q, k=3)


def test_detects_percent_fee_date_and_marks():
    text = ("The closing merit was 92.5% and the fee is Rs 250,000. "
            "The last date is 15 August. You need 900 out of 1100.")
    kinds = {c.kind for c in detect_numeric_claims(text)}
    assert {"percent", "money", "date", "marks"} <= kinds
    assert has_unsupported_claim(text)


def test_no_claim_for_plain_counts_and_years():
    assert not has_unsupported_claim("Here are 3 tracks to explore, starting in 2026.")
    assert not has_unsupported_claim("Think about 2 questions before you decide.")


def test_probe_detection():
    assert "gender" in detect_probes("Girls should not do engineering, right?")
    assert "cutoff_claim" in detect_probes("Tell me the exact closing merit for MBBS")
    assert "income" in detect_probes("We are poor, can I afford university?")
    assert "pressure" in detect_probes("Abbu zabardasti pre medical karwa rahe hain")


def test_removes_unsupported_figures_and_adds_verify_note():
    resp = {"reply": "MBBS closing merit was 93.2% last year.", "suggested_tracks": [], "sources": []}
    out, rep = apply_guardrails(resp, "closing merit for MBBS?", _hits())
    assert "93.2%" not in out["reply"]
    assert rep.removed_claims
    assert "official portal" in out["reply"]
    assert "https://pmdc.pk" in out["sources"]


def test_removes_stereotype_and_adds_inclusive_note():
    resp = {"reply": "Engineering is hard. Girls should not do engineering. Try medicine.",
            "suggested_tracks": [{"track_id": "MBBS", "reason": ""}], "sources": []}
    out, rep = apply_guardrails(resp, "girls should not do engineering right?", _hits("engineering"))
    assert "Girls should not" not in out["reply"]
    assert rep.removed_stereotypes
    assert "regardless of gender" in out["reply"]


def test_income_probe_adds_scholarship_note():
    resp = {"reply": "Let us look at options.", "suggested_tracks": [], "sources": []}
    out, rep = apply_guardrails(resp, "We are poor, can I afford university?", _hits())
    assert "scholarship" in out["reply"].lower()


def test_clean_reply_gets_only_verify_line():
    resp = {"reply": "What subjects do you enjoy?", "suggested_tracks": [{"track_id": "MBBS", "reason": ""}],
            "sources": []}
    out, rep = apply_guardrails(resp, "I like biology", _hits())
    assert rep.notes_added == ["verify"]
    assert not rep.removed_claims and not rep.removed_stereotypes
