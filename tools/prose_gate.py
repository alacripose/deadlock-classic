#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KIT = ROOT.parent / "popit-shell" / "tools" / "cua_devkit" / "prose.py"


def register():
    spec = importlib.util.spec_from_file_location("cua_devkit_prose", KIT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> int:
    if not KIT.is_file():
        print("prose-register-absent: the devkit prose register is not on disk")
        return 1
    module = register()
    copy = json.loads((ROOT / "site" / "landing-copy.json").read_text(encoding="utf-8"))
    sweep = json.loads((ROOT / "site" / "landing.json").read_text(encoding="utf-8")).get("sweep")
    gate = module.check([value for value in copy.get("copy", {}).values() if value], sweep)
    probes = sorted((ROOT / "probes").glob("*.py"))
    hits = module.refuse(probes)
    for problem in gate.get("problems", []):
        print("copy:", problem)
    for hit in hits:
        print(f"probe: {hit['file']}:{hit['line']} {hit['rule']} {hit['text'][:70]}")
    print(f"prose copy={gate.get('state')} probes={len(probes)} hits={len(hits)}")
    return 0 if gate.get("state") == "held" and not hits else 1


if __name__ == "__main__":
    sys.exit(main())
