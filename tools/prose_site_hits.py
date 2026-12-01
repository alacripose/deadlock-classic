#!/usr/bin/env python3
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INVENTORY = ROOT.parent / "popit-shell" / "docs" / "prose" / "deadlock-classic" / "inventory.json"


def main() -> int:
    body = json.loads(INVENTORY.read_text(encoding="utf-8"))
    hits = body.get("hits_detail") or []
    chosen = [hit for hit in hits if str(hit.get("file", "")).startswith(("site/", "tools/landing.py"))]
    print(f"inventory {body.get('at')} strings {len(body.get('files') or [])} hits {len(hits)} site {len(chosen)}")
    for hit in chosen:
        print(f"{hit['file']}:{hit['line']} {hit['rule']} {hit['text'][:120]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
