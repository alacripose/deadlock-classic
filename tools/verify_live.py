#!/usr/bin/env python3
from __future__ import annotations

import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://alacripose.github.io/deadlock-classic/"


def main() -> int:
    local = (ROOT / "site" / "index.html").read_bytes().replace(b"\r\n", b"\n")
    for attempt in range(12):
        try:
            request = urllib.request.Request(BASE + "?v=" + str(int(time.time())),
                                             headers={"Cache-Control": "no-cache"})
            live = urllib.request.urlopen(request, timeout=30).read().replace(b"\r\n", b"\n")
            if live == local:
                print(f"live page identical to site/index.html ({len(live)} bytes)")
                break
            print(f"attempt {attempt}: live {len(live)} bytes, local {len(local)} bytes")
        except OSError as error:
            print(f"attempt {attempt}: {type(error).__name__}: {error}")
        time.sleep(10)
    else:
        print("live page did not converge")
        return 1
    failed = 0
    for name in ("controls.css", "contour.js", "contour.json"):
        try:
            answer = urllib.request.urlopen(BASE + name, timeout=30)
            body = answer.read()
            print(f"{name} {answer.status} {answer.headers.get('content-type')} {len(body)} bytes")
        except OSError as error:
            print(f"{name} {type(error).__name__}: {error}")
            failed += 1
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
