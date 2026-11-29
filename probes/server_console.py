import argparse
import json
import socket
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=27118)
    parser.add_argument("--seconds", type=float, default=30)
    parser.add_argument("--out", default="artifacts/server-console.txt")
    args = parser.parse_args()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    chunks = []
    error = None
    started = time.time()
    try:
        with socket.create_connection(("127.0.0.1", int(args.port)), timeout=5) as link:
            link.sendall(b"net_showudp 0\n")
            link.settimeout(1.0)
            while time.time() - started < args.seconds:
                try:
                    data = link.recv(65536)
                except socket.timeout:
                    continue
                if not data:
                    break
                chunks.append(data)
    except OSError as failure:
        error = str(failure)[:300]
    text = b"".join(chunks).decode("utf-8", "replace")
    out.write_text(text, encoding="utf-8")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    matches = [line for line in lines
               if any(token in line.lower() for token in
                      ("client: connected", "clientputinserver", "client connected"))]
    body = {
        "schema": "deadlock-classic.server-console/1",
        "ok": error is None,
        "port": int(args.port),
        "seconds": round(time.time() - started, 1),
        "bytes": len(text.encode("utf-8")),
        "lines": len(lines),
        "matches": matches[-20:],
        "out": str(out),
        "error": error,
    }
    print(json.dumps(body, indent=2))
    return 0 if error is None and matches else 2


if __name__ == "__main__":
    sys.exit(main())
