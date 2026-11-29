import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from classic import session


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--game", required=True)
    parser.add_argument("--port", type=int, default=27115)
    parser.add_argument("--map", default="dl_midtown")
    parser.add_argument("--log", required=True)
    parser.add_argument("--timeout", type=int, default=300)
    args = parser.parse_args()
    result = session.launch_server(args.game, args.port, args.map, args.log, timeout_s=args.timeout)
    body = {
        "schema": "deadlock-classic.live-server/1",
        "ok": True,
        "server": {key: value for key, value in result.items() if key not in ("process", "handle")},
    }
    print(json.dumps(body, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
