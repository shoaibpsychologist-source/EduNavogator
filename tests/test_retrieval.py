import re

from edunavigator.normalize import normalize
from edunavigator.retrieval import Retriever, format_context, load_kb, track_ids


def test_kb_size_and_required_fields():
    entries = load_kb()["entries"]
    assert len(entries) >= 40
    for e in entries:
        for f in ("id", "type", "name", "description", "source_url", "last_verified", "verify"):
            assert f in e, (e.get("id"), f)
        assert re.match(r"^https?://", e["source_url"])
        # policy: numeric facts stay null until verified by the team
        assert all(v is None for v in e["numeric_facts"].values()) or e["verify"] is False


def test_ids_unique():
    ids = [e["id"] for e in load_kb()["entries"]]
    assert len(ids) == len(set(ids))


def test_top_hits_english():
    r = Retriever()
    assert r.search("I love drawing and fashion design", k=1)[0].id == "BFA_DESIGN"
    top = [h.id for h in r.search("coding computer games", k=3)]
    assert "BS_COMPUTER_SCIENCE" in top


def test_roman_urdu_after_normalization():
    r = Retriever()
    q = normalize("mjhe kompyuter pe coding pasand hai").normalized
    assert "BS_COMPUTER_SCIENCE" in [h.id for h in r.search(q, k=3)]
    q2 = normalize("mujhe dakter banna hai").normalized
    assert r.search(q2, k=1)[0].id in {"MBBS", "FSC_PRE_MEDICAL"}


def test_hits_carry_sources_and_tracks_only_filter():
    r = Retriever()
    hits = r.search("mdcat entry test", k=5, tracks_only=True)
    tracks = set(track_ids())
    assert hits and all(h.id in tracks for h in hits)
    assert all(h.source_url.startswith("http") for h in hits)
    assert "Source:" in format_context(hits)


def test_empty_query_returns_nothing():
    assert Retriever().search("", k=3) == []
