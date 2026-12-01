import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from classic import chatbridge


def emit(result):
    print(json.dumps(result, ensure_ascii=False, sort_keys=True), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inbox", default="/var/lib/deadlock-classic/residents/civ01/chat-inbox.jsonl")
    parser.add_argument("--root", default="/var/lib/deadlock-classic")
    parser.add_argument("--resident", default="civ01")
    parser.add_argument("--match")
    parser.add_argument("--poll", type=float, default=1.0)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    if args.once:
        emit(chatbridge.ingest_inbox(args.inbox, args.root, args.resident, match_id=args.match))
        return 0
    chatbridge.follow(args.inbox, args.root, args.resident, match_id=args.match,
                      poll_s=args.poll, on_batch=emit)
    return 0


if __name__ == "__main__":
    sys.exit(main())
