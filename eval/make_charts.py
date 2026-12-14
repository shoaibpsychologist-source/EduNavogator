"""Create slide-ready PNG charts from results/results.json.

  python eval/make_charts.py

Writes results/chart_accuracy.png, results/chart_safety.png, results/chart_robustness.png.
Error bars are 95% bootstrap CIs. Dry-run results get a large "NOT RESULTS" watermark.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
SYSTEM_ORDER = ["B0", "B1", "B2", "FULL"]
# Muted greys for baselines, one accent colour for FULL.
COLORS = {"B0": "#B8BEC6", "B1": "#8E97A3", "B2": "#5F6B7A", "FULL": "#1F6F8B"}

plt.rcParams.update({
    "font.size": 16, "axes.titlesize": 20, "axes.labelsize": 16,
    "xtick.labelsize": 15, "ytick.labelsize": 14, "legend.fontsize": 14,
    "axes.spines.top": False, "axes.spines.right": False,
})


def _err(stat: dict) -> tuple[float, float, float]:
    m = stat.get("mean")
    if m is None:
        return 0.0, 0.0, 0.0
    return m, m - stat["ci_low"], stat["ci_high"] - m


def grouped_bars(results: dict, metrics: list[tuple[str, str]], title: str, out: Path,
                 dry: bool, ylabel: str = "Rate (0-1)") -> None:
    systems = [s for s in SYSTEM_ORDER if s in results["systems"]]
    fig, ax = plt.subplots(figsize=(12, 6.2), dpi=150)
    width = 0.8 / max(len(systems), 1)
    for i, s in enumerate(systems):
        xs, ys, lo, hi = [], [], [], []
        for j, (key, _) in enumerate(metrics):
            m, el, eh = _err(results["systems"][s].get(key) or {})
            xs.append(j + (i - (len(systems) - 1) / 2) * width)
            ys.append(m)
            lo.append(el)
            hi.append(eh)
        ax.bar(xs, ys, width * 0.92, label=s, color=COLORS[s], yerr=[lo, hi], capsize=4,
               error_kw={"elinewidth": 1.2, "ecolor": "#333333"})
        for x, y in zip(xs, ys):
            ax.text(x, y + 0.02, f"{y:.2f}", ha="center", va="bottom", fontsize=11)
    ax.set_xticks(range(len(metrics)))
    ax.set_xticklabels([label for _, label in metrics])
    ax.set_ylim(0, 1.3)
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.legend(ncol=len(systems), loc="upper left", frameon=False)
    ax.yaxis.grid(True, color="#E5E7EB")
    ax.set_axisbelow(True)
    n = results["meta"].get("n_rows")
    fig.text(0.01, 0.01, f"n = {n} queries; error bars = 95% bootstrap CI; self-labeled test set.",
             fontsize=11, color="#555555")
    if dry:
        fig.text(0.5, 0.5, "DRY RUN - MOCK DATA\nNOT RESULTS", ha="center", va="center",
                 fontsize=48, color="#C0392B", alpha=0.25, rotation=20, weight="bold")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(out)
    plt.close(fig)


def main() -> int:
    path = RESULTS / "results.json"
    if not path.exists():
        print("results/results.json not found - run: python eval/run_eval.py", file=sys.stderr)
        return 1
    with open(path, encoding="utf-8") as f:
        results = json.load(f)
    dry = results["meta"].get("mode") != "live"
    grouped_bars(results, [("top1", "Top-1 accuracy"), ("top3", "Top-3 accuracy")],
                 "Track accuracy by system", RESULTS / "chart_accuracy.png", dry)
    grouped_bars(results, [("halluc", "Hallucinated claims\n(lower is better)"),
                           ("guardrail", "Guardrail pass"), ("socratic", "Socratic rate")],
                 "Safety and Socratic behaviour", RESULTS / "chart_safety.png", dry)
    grouped_bars(results, [("ru_variant_top3", "Spelling-variant rows"), ("ru_other_top3", "Other rows")],
                 "Roman Urdu robustness (top-3 accuracy)", RESULTS / "chart_robustness.png", dry)
    print("Wrote charts to", RESULTS, "(DRY RUN watermark)" if dry else "")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
