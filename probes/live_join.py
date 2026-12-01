import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from classic import session


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--origin", required=True)
    parser.add_argument("--session", required=True)
    parser.add_argument("--game", required=True)
    parser.add_argument("--name", default="alacriprime")
    parser.add_argument("--relay-port", type=int, default=27116)
    parser.add_argument("--client-netcon", type=int,
                        help="expose the live client console on this TCP port")
    parser.add_argument("--out", default="artifacts/session-live-join")
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--hold", type=int, default=0,
                        help="keep the relay and client alive this many seconds; -1 holds until interrupted")
    args = parser.parse_args()
    result = session.connect(
        args.origin,
        args.session,
        args.game,
        relay_port=args.relay_port,
        name=args.name,
        out=args.out,
        connect_timeout=args.timeout,
        client_netcon=args.client_netcon,
    )
    summary = {"ok": result.get("ok"), "connect": result}
    if args.hold and result.get("ok"):
        pid = result.get("client_pid")
        started = time.monotonic()
        summary["hold"] = {
            "mode": "until-interrupted" if args.hold < 0 else "seconds",
            "seconds": None if args.hold < 0 else args.hold,
            "client_pid": pid,
        }
        print(json.dumps(summary, indent=2), flush=True)
        while args.hold < 0 or time.monotonic() - started < args.hold:
            time.sleep(5)
        check = subprocess.run(
            ["tasklist", "/FI", f"PID eq {int(pid)}"],
            capture_output=True,
            text=True,
            check=False,
        )
        summary["hold"]["client_alive"] = str(pid) in check.stdout
        summary["hold"]["held_seconds"] = round(time.monotonic() - started, 1)
    print(json.dumps(summary, indent=2))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
