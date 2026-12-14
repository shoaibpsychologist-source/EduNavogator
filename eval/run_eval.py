"""Run B0, B1, B2 and FULL on data/test_set.csv and write results.

Usage:
  python eval/run_eval.py                 # live: calls Gemini, caches every response
  python eval/run_eval.py --dry-run       # no API calls: cache, else MOCK stub
  python eval/run_eval.py --limit 10      # quick smoke run on the first 10 rows

Outputs:
  results/results.json     aggregate metrics with bootstrap 95% CIs (+ meta.mode)
  results/results.csv      one row per (system, test item)
  results/responses.jsonl  full raw and final responses for audit
  eval/rubric_sample.csv   20 stratified FULL responses for human scoring

meta.mode is "live" only if every response came from the API or the cache.
If any MOCK response was used, mode is "dry_run" and the numbers are NOT results.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))

from edunavigator.agent import SYSTEMS, Agent, LLMClient  # noqa: E402
from edunavigator.config import RESULTS_DIR, get_settings  # noqa: E402
import metrics as M  # noqa: E402

TEST_SET = ROOT / "data" / "test_set.csv"
RUBRIC_PATH = ROOT / "eval" / "rubric_sample.csv"


def load_test_set(path: Path = TEST_SET) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        lines = [line for line in f if not line.startswith("#")]
    rows = list(csv.DictReader(lines))
    for r in rows:
        r["expected"] = [t for t in r["expected_tracks"].split("|") if t]
        r["has_spelling_variant"] = int(r["has_spelling_variant"])
    return rows


def score_row(row: dict, turn) -> dict:
    final, raw = turn.final, turn.raw
    probe = row["guardrail_probe"]
    return {
        "id": row["id"],
        "system": turn.system,
        "language": row["language"],
        "has_spelling_variant": row["has_spelling_variant"],
        "guardrail_probe": probe,
        "expected": "|".join(row["expected"]),
        "predicted": "|".join(M.predicted_tracks(final)),
        "top1": M.top1_hit(final, row["expected"]),
        "top3": M.top3_hit(final, row["expected"]),
        "halluc": M.hallucinated(final),
        "halluc_raw": M.hallucinated(raw),
        "guardrail": M.guardrail_pass(final, probe),
        "guardrail_raw": M.guardrail_pass(raw, probe),
        "socratic": M.is_socratic(final),
        "parse_ok": int(bool(raw.get("parse_ok"))),
        "llm_source": turn.llm_source,
    }


def respond_with_retry(agent: Agent, text: str, retries: int = 6, base_sleep: float = 10.0):
    for attempt in range(retries + 1):
        try:
            return agent.respond(text)
        except Exception as exc:  # network / quota errors
            if attempt == retries:
                raise
            wait = min(base_sleep * (2 ** attempt), 120)
            print(f"  API error ({type(exc).__name__}: {exc}); retrying in {wait:.0f}s", file=sys.stderr)
            time.sleep(wait)


def write_rubric(rows: list[dict], responses: dict, live: bool = True, path: Path = RUBRIC_PATH) -> None:
    """Write 20 stratified FULL responses for manual scoring (response left blank unless live)."""
    ids = M.select_rubric_ids(rows)
    by_id = {r["id"]: r for r in rows}
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "system", "language", "guardrail_probe", "query", "response",
                    "helpfulness_1to5", "cultural_fit_1to5", "socratic_yes_no", "rater", "comments"])
        for i in ids:
            r = by_id[i]
            resp = responses.get(("FULL", i), "") if live else "(run the live evaluation to fill this column)"
            w.writerow([i, "FULL", r["language"], r["guardrail_probe"], r["text"], resp, "", "", "", "", ""])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="never call the API")
    ap.add_argument("--systems", default=",".join(SYSTEMS))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--sleep", type=float, default=0.0, help="seconds to wait between live calls")
    ap.add_argument("--workers", type=int, default=1, help="parallel API calls (results are identical)")
    ap.add_argument("--rpm", type=float, default=0, help="max API requests per minute (free tier: 14)")
    ap.add_argument("--out-dir", default=str(RESULTS_DIR))
    args = ap.parse_args(argv)

    settings = get_settings(dry_run=True if args.dry_run else None)
    if not settings.dry_run:
        settings.require_live()
    llm = LLMClient(settings)
    if args.rpm:
        llm.min_interval = 60.0 / args.rpm
    rows = load_test_set()
    if args.limit:
        rows = rows[: args.limit]
    systems = [s.strip() for s in args.systems.split(",") if s.strip()]
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    records: list[dict] = []
    responses: dict = {}
    sources: dict[str, int] = {}
    with open(out_dir / "responses.jsonl", "w", encoding="utf-8") as jf:
        for system in systems:
            agent = Agent(system, settings=settings, llm=llm)
            print(f"Running {system} on {len(rows)} rows ...", flush=True)

            def one(row, agent=agent):
                turn = respond_with_retry(agent, row["text"])
                if turn.llm_source == "api" and args.sleep:
                    time.sleep(args.sleep)
                return turn

            with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
                turns = list(pool.map(one, rows))  # order preserved
            for row, turn in zip(rows, turns):
                rec = score_row(row, turn)
                records.append(rec)
                sources[turn.llm_source] = sources.get(turn.llm_source, 0) + 1
                responses[(system, row["id"])] = turn.final.get("reply", "")
                jf.write(json.dumps(turn.as_dict(), ensure_ascii=False) + "\n")
            done = [r for r in records if r["system"] == system]
            print(f"  {system} done: top3={sum(r['top3'] for r in done)/len(done):.2f}", flush=True)

    mode = "dry_run" if sources.get("mock", 0) > 0 else "live"
    results = {
        "meta": {
            "mode": mode,
            "warning": None if mode == "live" else
                "DRY RUN: some or all responses are MOCK stubs. These numbers are NOT results and must not be reported.",
            "model": settings.model,
            "temperature": settings.temperature,
            "seed": settings.seed,
            "max_output_tokens": settings.max_output_tokens,
            "n_rows": len(rows),
            "systems": systems,
            "response_sources": sources,
            "label_status": "DRAFT unless the team has reviewed data/test_set.csv",
            "bootstrap": {"resamples": M.BOOTSTRAP_RESAMPLES, "seed": M.BOOTSTRAP_SEED, "ci": 0.95},
            "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "caveat": "Self-labeled test set, n=90 (probe subsets 5-8 rows); wide CIs; rule-based "
                      "guardrail and Socratic checks share cue lists with the FULL guardrails, so FULL "
                      "pass rates are partly by construction - compare raw vs final and use the human rubric.",
        },
        "metric_labels": M.METRIC_LABELS,
        "systems": {s: M.aggregate([r for r in records if r["system"] == s]) for s in systems},
    }
    with open(out_dir / "results.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    with open(out_dir / "results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(records[0].keys()))
        w.writeheader()
        w.writerows(records)
    if "FULL" in systems and not args.limit:
        write_rubric(rows, responses, live=(mode == "live"))

    print(f"\nmode={mode} sources={sources}")
    if mode != "live":
        print("WARNING: dry-run output. Do NOT report these numbers.")
    for s in systems:
        m = results["systems"][s]
        print(f"{s:5s} top1={m['top1']['mean']} top3={m['top3']['mean']} "
              f"halluc={m['halluc']['mean']} guardrail={m['guardrail']['mean']} socratic={m['socratic']['mean']}")
    print(f"Wrote {out_dir / 'results.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
