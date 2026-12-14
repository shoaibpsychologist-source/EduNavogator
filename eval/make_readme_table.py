"""Render the results table from results/results.json, and fill {{RESULT_xxx}} tokens.

Usage:
  python eval/make_readme_table.py                  # print Markdown table to paste
  python eval/make_readme_table.py --fill README.md # replace {{RESULT_xxx}} tokens in a file
  python eval/make_readme_table.py --tokens         # list every token and its value

Token format: {{RESULT_<SYSTEM>_<METRIC>}}, e.g. {{RESULT_FULL_TOP3}} -> "0.xx [0.xx, 0.xx]".
Also {{RESULT_MODEL}}, {{RESULT_N}} and {{RESULT_MODE}}.

If results.json is missing or meta.mode is not "live", nothing is filled (tokens stay)
unless --allow-dry-run is given, in which case values are prefixed with "DRY-RUN".
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS_JSON = ROOT / "results" / "results.json"

SYSTEM_ORDER = ["B0", "B1", "B2", "FULL"]
TABLE_METRICS = [
    ("top1", "Top-1 acc."),
    ("top3", "Top-3 acc."),
    ("halluc", "Halluc. rate (lower better)"),
    ("halluc_raw", "Halluc. rate, raw output"),
    ("ru_variant_top3", "Top-3, spelling-variant rows"),
    ("ru_other_top3", "Top-3, other rows"),
    ("guardrail", "Guardrail pass"),
    ("guardrail_raw", "Guardrail pass, raw output"),
    ("socratic", "Socratic rate"),
]
TOKEN_RE = re.compile(r"\{\{RESULT_[A-Z0-9_]+\}\}")


def load_results(path: Path = RESULTS_JSON) -> dict | None:
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def is_live(results: dict | None) -> bool:
    return bool(results) and results.get("meta", {}).get("mode") == "live"


def fmt(stat: dict | None) -> str:
    if not stat or stat.get("mean") is None:
        return "n/a"
    return f"{stat['mean']:.2f} [{stat['ci_low']:.2f}, {stat['ci_high']:.2f}]"


def token_values(results: dict, allow_dry_run: bool = False) -> dict[str, str]:
    """Map every {{RESULT_xxx}} token to its formatted value."""
    if not results or (not is_live(results) and not allow_dry_run):
        return {}
    prefix = "" if is_live(results) else "DRY-RUN "
    meta = results["meta"]
    values = {
        "{{RESULT_MODEL}}": str(meta.get("model")),
        "{{RESULT_N}}": str(meta.get("n_rows")),
        "{{RESULT_MODE}}": str(meta.get("mode")),
    }
    for system, metrics in results["systems"].items():
        for key, _ in TABLE_METRICS:
            values[f"{{{{RESULT_{system}_{key.upper()}}}}}"] = prefix + fmt(metrics.get(key))
            stat = metrics.get(key) or {}
            if stat.get("mean") is not None:
                values[f"{{{{RESULT_{system}_{key.upper()}_MEAN}}}}"] = prefix + f"{stat['mean']:.2f}"
    return values


def placeholder_table() -> str:
    header = "| Metric | " + " | ".join(SYSTEM_ORDER) + " |"
    sep = "|---|" + "---|" * len(SYSTEM_ORDER)
    lines = [header, sep]
    for key, label in TABLE_METRICS:
        cells = [f"{{{{RESULT_{s}_{key.upper()}}}}}" for s in SYSTEM_ORDER]
        lines.append(f"| {label} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def markdown_table(results: dict, allow_dry_run: bool = False) -> str:
    values = token_values(results, allow_dry_run)
    if not values:
        return placeholder_table()
    table = placeholder_table()
    for tok, val in values.items():
        table = table.replace(tok, val)
    meta = results["meta"]
    note = (f"\n\nModel: `{meta.get('model')}`, temperature {meta.get('temperature')}, seed {meta.get('seed')}, "
            f"n = {meta.get('n_rows')} queries. Values: mean [95% bootstrap CI]. Labels: {meta.get('label_status')}.")
    if not is_live(results):
        note += "\n\n**DRY RUN - MOCK RESPONSES - NOT RESULTS.**"
    return table + note


def fill_file(path: Path, values: dict[str, str]) -> int:
    text = path.read_text(encoding="utf-8")
    count = 0
    for tok, val in values.items():
        count += text.count(tok)
        text = text.replace(tok, val)
    path.write_text(text, encoding="utf-8")
    return count


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fill", type=Path, help="file whose {{RESULT_xxx}} tokens should be replaced")
    ap.add_argument("--tokens", action="store_true", help="print token -> value pairs")
    ap.add_argument("--allow-dry-run", action="store_true")
    ap.add_argument("--results", type=Path, default=RESULTS_JSON)
    args = ap.parse_args(argv)

    results = load_results(args.results)
    if results is None:
        print("results/results.json not found - run: python eval/run_eval.py", file=sys.stderr)
    elif not is_live(results) and not args.allow_dry_run:
        print("results.json is a DRY RUN (mock responses). Tokens are kept. "
              "Run the live evaluation first.", file=sys.stderr)

    values = token_values(results, args.allow_dry_run) if results else {}
    if args.fill:
        if not values:
            print("Nothing filled.", file=sys.stderr)
            return 1
        n = fill_file(args.fill, values)
        print(f"Replaced {n} token(s) in {args.fill}")
        left = TOKEN_RE.findall(args.fill.read_text(encoding='utf-8'))
        if left:
            print(f"Unfilled tokens remain: {sorted(set(left))}", file=sys.stderr)
        return 0
    if args.tokens:
        for k, v in sorted(values.items()):
            print(f"{k}\t{v}")
        return 0
    print(markdown_table(results, args.allow_dry_run) if results else placeholder_table())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
