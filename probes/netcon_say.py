import argparse
import json
import socket
import time
from pathlib import Path


def send(port, text, seconds=3.0, wake=True, newline="\r\n"):
    started = time.monotonic()
    deadline = started + float(seconds)
    chunks = []
    error = None
    try:
        with socket.create_connection(("127.0.0.1", int(port)), timeout=8) as link:
            link.settimeout(0.5)
            if wake:
                link.sendall(newline.encode("utf-8"))
                time.sleep(0.3)
            link.sendall((text + newline).encode("utf-8"))
            while time.monotonic() < deadline:
                try:
                    data = link.recv(65536)
                except socket.timeout:
                    continue
                if not data:
                    break
                chunks.append(data)
    except OSError as failure:
        error = str(failure)[:300]
    output = b"".join(chunks).decode("utf-8", "replace")
    return {
        "schema": "deadlock-classic.netcon-say/1",
        "ok": error is None,
        "port": int(port),
        "text": text,
        "seconds": round(time.monotonic() - started, 2),
        "bytes": len(output.encode("utf-8")),
        "error": error,
        "tail": output[-1200:],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--text", required=True)
    parser.add_argument("--seconds", type=float, default=3.0)
    parser.add_argument("--out")
    args = parser.parse_args()
    body = send(args.port, args.text, args.seconds)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(body, indent=2))
    return 0 if body["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
