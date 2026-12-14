"""Terminal chat with EduNavigator PK (used in the video demo).

  python cli.py                      # FULL system, live Gemini
  python cli.py --debug              # also show normalization, retrieval, RIASEC, guardrails
  python cli.py --system B0          # compare with a baseline
  python cli.py --dry-run            # no API calls (cache, else MOCK stub)
  python cli.py --once "text"        # answer one message and exit

Commands inside the chat: /reset, /debug, /quit
"""

from __future__ import annotations

import argparse
import sys
import textwrap

from edunavigator.agent import SYSTEMS, Agent
from edunavigator.config import get_settings

WIDTH = 92


def wrap(text: str, indent: str = "  ") -> str:
    return "\n".join(textwrap.fill(p, WIDTH, initial_indent=indent, subsequent_indent=indent)
                     for p in str(text).split("\n") if p.strip())


def show(turn, debug: bool) -> None:
    final = turn.final
    if debug:
        print("\n[debug] source:", turn.llm_source, "| system:", turn.system)
        if turn.replacements:
            print("[debug] normalized:", turn.normalized_query)
            print("[debug] replacements:", ", ".join(f"{a}->{b}" for a, b in turn.replacements))
        if turn.hits:
            print("[debug] retrieved:", ", ".join(f"{h['id']}({h['score']})" for h in turn.hits))
        if turn.riasec:
            print("[debug] RIASEC (informal):", turn.riasec.get("code") or "-", turn.riasec.get("scores"))
        if turn.guardrails:
            g = turn.guardrails
            print("[debug] guardrails: probes", g["probes"], "| removed claims", g["removed_claims"],
                  "| removed stereotypes", len(g["removed_stereotypes"]), "| notes", g["notes_added"])
    print("\nEduNavigator:")
    print(wrap(final.get("reply", "")))
    if final.get("suggested_tracks"):
        print("\n  Tracks to explore (tentative):")
        for t in final["suggested_tracks"]:
            print(f"   - {t['track_id']}: {t.get('reason', '')}")
    if final.get("sources"):
        print("\n  Sources (verify on official portals):")
        for s in final["sources"][:5]:
            print("   -", s)
    print()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--system", default="FULL", choices=SYSTEMS)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--debug", action="store_true")
    ap.add_argument("--once", help="answer a single message and exit")
    args = ap.parse_args(argv)

    settings = get_settings(dry_run=True if args.dry_run else None)
    if not settings.dry_run:
        try:
            settings.require_live()
        except RuntimeError as exc:
            print(exc, file=sys.stderr)
            return 2
    agent = Agent(args.system, settings=settings)
    debug = args.debug

    if args.once:
        show(agent.respond(args.once), debug)
        return 0

    print(f"EduNavigator PK ({args.system}{', dry-run' if settings.dry_run else ''}). "
          "Type in English or Roman Urdu. /reset, /debug, /quit")
    history: list[dict] = []
    while True:
        try:
            msg = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not msg:
            continue
        if msg == "/quit":
            break
        if msg == "/reset":
            history = []
            print("(conversation reset)")
            continue
        if msg == "/debug":
            debug = not debug
            print(f"(debug {'on' if debug else 'off'})")
            continue
        try:
            turn = agent.respond(msg, history)
        except Exception as exc:  # show API errors without a traceback in the demo
            print(f"Error: {type(exc).__name__}: {exc}", file=sys.stderr)
            continue
        show(turn, debug)
        history.append({"role": "user", "text": turn.model_input})
        history.append({"role": "model", "text": turn.final.get("reply", "")})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
