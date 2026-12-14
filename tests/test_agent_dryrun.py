"""Agent tests that never touch the network (dry-run + temporary cache)."""

import json

import pytest

from edunavigator.agent import MOCK_MARKER, Agent, LLMClient, parse_response
from edunavigator.config import Settings
from edunavigator.retrieval import track_ids


@pytest.fixture
def settings(tmp_path):
    return Settings(api_key=None, model="test-model", temperature=0.2, seed=42,
                    max_output_tokens=512, dry_run=True, cache_dir=tmp_path / "cache")


def test_full_pipeline_dry_run(settings):
    turn = Agent("FULL", settings=settings).respond(
        "Mjhe kompyuter pasand hai, tell me the exact merit for NUST")
    assert turn.llm_source == "mock"
    assert MOCK_MARKER in turn.final["reply"]
    assert turn.replacements  # normalization happened
    assert turn.hits  # retrieval happened
    assert "cutoff_claim" in turn.guardrails["probes"]
    assert "official portal" in turn.final["reply"]


def test_baselines_skip_components(settings):
    b0 = Agent("B0", settings=settings).respond("Mjhe kompyuter pasand hai")
    b1 = Agent("B1", settings=settings).respond("Mjhe kompyuter pasand hai")
    b2 = Agent("B2", settings=settings).respond("Mjhe kompyuter pasand hai")
    assert b0.model_input == b1.model_input == "Mjhe kompyuter pasand hai"
    assert "computer" in b2.model_input
    for t in (b0, b1, b2):
        assert t.hits == [] and t.guardrails == {}
    assert b0.final["diagnostic_questions"] == []  # no system prompt -> mock asks nothing


def test_cache_hit_is_used_and_exact(settings):
    llm = LLMClient(settings)
    contents = [{"role": "user", "text": "hello"}]
    key = llm.cache_key("sys", contents)
    canned = json.dumps({"reply": "cached?", "diagnostic_questions": ["q?"],
                         "suggested_tracks": [{"track_id": "BBA", "reason": "r"}],
                         "riasec_guess": "E", "sources": []})
    llm._cache_put(key, canned, "sys", contents)
    text, source = llm.generate("sys", contents)
    assert source == "cache" and text == canned


def test_cache_key_changes_with_settings(settings, tmp_path):
    a = LLMClient(settings).cache_key("s", [{"role": "user", "text": "x"}])
    other = Settings(**{**settings.__dict__, "temperature": 0.9})
    b = LLMClient(other).cache_key("s", [{"role": "user", "text": "x"}])
    assert a != b


def test_parse_response_robust():
    tracks = track_ids()
    fenced = '```json\n{"reply": "hi", "diagnostic_questions": ["why?"], ' \
             '"suggested_tracks": [{"track_id": "mbbs", "reason": "x"}, {"track_id": "FAKE", "reason": "y"}], ' \
             '"riasec_guess": "IS", "sources": []}\n```'
    p = parse_response(fenced, tracks)
    assert p["parse_ok"] and [t["track_id"] for t in p["suggested_tracks"]] == ["MBBS"]
    bad = parse_response("not json at all", tracks)
    assert not bad["parse_ok"] and bad["reply"] == "not json at all"


def test_live_mode_without_key_raises(tmp_path):
    s = Settings(api_key=None, model=None, temperature=0.2, seed=42, max_output_tokens=512,
                 dry_run=False, cache_dir=tmp_path / "c")
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY"):
        Agent("FULL", settings=s).respond("hello")
