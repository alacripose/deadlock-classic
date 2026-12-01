import argparse
import json
import socket
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from classic import chatlog


def netcon(port, line, newline="\r\n"):
    with socket.create_connection(("127.0.0.1", int(port)), timeout=8) as link:
        link.settimeout(1.0)
        link.sendall(newline.encode("utf-8"))
        time.sleep(0.2)
        link.sendall((line + newline).encode("utf-8"))
        time.sleep(0.4)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--log", required=True, help="engine server log carrying [All Chat] lines")
    parser.add_argument("--root", default="/var/lib/deadlock-classic")
    parser.add_argument("--resident", default="civ01")
    parser.add_argument("--self-name", help="chat name of the civilian, ignored as inbound")
    parser.add_argument("--match")
    parser.add_argument("--poll", type=float, default=1.0)
    parser.add_argument("--reply-port", type=int, default=0,
                        help="server netcon port; when set the civilian answers in match chat")
    parser.add_argument("--from-end", action="store_true", help="skip chat already in the log")
    args = parser.parse_args()

    def on_batch(result):
        print(json.dumps(result, ensure_ascii=False, sort_keys=True), flush=True)
        if not args.reply_port:
            return
        for item in result.get("learned", []):
            if item.get("duplicate") or not item.get("reply"):
                continue
            text = str(item["reply"]).replace('"', "'")
            netcon(args.reply_port, f'dw_civ_say {args.resident} "{text}"')

    chatlog.follow(args.log, args.root, args.resident, match_id=args.match, poll_s=args.poll,
                   on_batch=on_batch, self_name=args.self_name or args.resident,
                   from_end=args.from_end)
    return 0


if __name__ == "__main__":
    sys.exit(main())
