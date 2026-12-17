"""Owner-only local event intake and intention management. No network or inference."""

import argparse
import json
from pathlib import Path
import sys
import time

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root / "app"), str(root)]
from mind import HOME, atomic
from notes import Presence, KINDS
from actions import TOOLS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("event", help="Read one JSON event from standard input")
    watch = commands.add_parser("watch")
    watch.add_argument("source")
    watch.add_argument("kind", choices=KINDS)
    watch.add_argument(
        "--days", type=int, default=7, choices=range(1, 366), metavar="1–365"
    )
    watch.add_argument("--action", choices=sorted(TOOLS))
    commands.add_parser("retire").add_argument("id")
    commands.add_parser("week")
    commands.add_parser("quiet").add_argument("state", choices=["on", "off"])
    args = parser.parse_args()
    p = Presence(HOME, None, None)
    if args.command == "event":
        p.observe(**json.load(sys.stdin))
    elif args.command == "watch":
        print(
            p.hands.intend(
                args.source, args.kind, time.time() + args.days * 86400, args.action
            )
        )
    elif args.command == "retire":
        p.hands.retire(args.id)
    elif args.command == "quiet":
        p.log("owner", "quiet", "manual override", args.state)
        if args.state == "on":
            atomic(HOME / "dnd", "quiet")
        else:
            (HOME / "dnd").unlink(missing_ok=True)
    else:
        print(json.dumps(p.week(), indent=2))


if __name__ == "__main__":
    main()
