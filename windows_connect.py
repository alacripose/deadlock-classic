#!/usr/bin/env python3
"""Connect a native Windows Deadlock client to a tunnelled scratch match.

Run this on the Windows machine that owns the Deadlock install:

    python windows_connect.py ^
      --origin https://station-fish-secretary-jeans.trycloudflare.com ^
      --session scratch-match-0005 ^
      --game "D:\\SteamLibrary\\steamapps\\common\\Deadlock" ^
      --name alacriprime

It reads the live session from the host, starts a local UDP relay on
127.0.0.1:27116 (WSS to the host's game tunnel), launches the native client
with ``+connect 127.0.0.1:27116``, waits for the engine to report a
connection, and posts the receipt to ``/session/<id>/joined``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", required=True, help="host base URL, https")
    parser.add_argument("--session", required=True, help="live session id")
    parser.add_argument("--game", required=True, help="Deadlock install root on this PC")
    parser.add_argument("--relay-port", type=int, default=27116)
    parser.add_argument("--name", default="player")
    parser.add_argument("--out", default=str(ROOT / "artifacts" / "session-windows"))
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--dry-run", action="store_true",
                        help="fetch the session, bind the relay and print the client command without launching")
    args = parser.parse_args(argv)

    if not str(args.origin).lower().startswith("https://"):
        parser.error("--origin must be https, except for loopback development")
    if not Path(args.game).is_dir():
        parser.error(f"--game is not a directory: {args.game}")
    try:
        import websockets  # noqa: F401
    except Exception:
        print("missing dependency: run  python -m pip install -r requirements.txt", file=sys.stderr)
        return 2
    try:
        from classic import session
    except Exception as error:
        print(f"cannot import classic.session: {error}", file=sys.stderr)
        return 2

    try:
        result = session.connect(args.origin, args.session, args.game,
                                 relay_port=args.relay_port, name=args.name,
                                 out=args.out, connect_timeout=args.timeout,
                                 dry_run=args.dry_run)
    except session.Refusal as error:
        print(json.dumps({"ok": False, "refusal": error.as_dict()}, indent=2), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
