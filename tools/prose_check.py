"""Delegate to the family gate of record. No rule lives in this repository.

The old copy checked eight files and skipped `docs/probes/**`, so a document the owner could
see failing passed here. This wrapper reads the pinned gate CI fetches, or the family checkout
on the owner's machine, and runs it over every prose surface the repository tracks. A missing
gate is `prose-checker-absent`, a refusal, never a pass.

    python tools/prose_check.py
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
CANDIDATES = (
    pathlib.Path("F:/Documents/prose-fundamentals/tools/family_prose_gate.py"),
    ROOT / "tools" / "cua_devkit" / "family_prose_gate.py",
    pathlib.Path("F:/prose-fundamentals/tools/family_prose_gate.py"),
)
GATE = next((path for path in CANDIDATES if path.is_file()), None)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--paths", nargs="*", default=[])
    args = parser.parse_args(argv)
    if GATE is None:
        print("prose-checker-absent: no family_prose_gate.py in tools/cua_devkit or the family folder")
        return 2
    spec = importlib.util.spec_from_file_location("family_prose_gate", GATE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if args.paths:
        paths = [pathlib.Path(item) for item in args.paths]
        hits, seen = module.scan(paths)
        report = {"prose_files": len(paths), "prose_strings": seen,
                  "findings": len(hits), "state": "pass" if not hits else "refused",
                  "sample": hits[:20]}
    else:
        report = module.scan_project(ROOT, 1)
    report["gate"] = str(GATE)
    print(json.dumps(report, indent=2))
    for row in report.get("sample") or []:
        print(f"{row.get('file')}:{row.get('line')}: {row.get('rule') or row.get('code')}: "
          f"{row.get('text') or row.get('detail')}", file=sys.stderr)
    print(f"prose files={report['prose_files']} strings={report['prose_strings']} "
          f"findings={report['findings']} state={report['state']}", file=sys.stderr)
    return 0 if report["state"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
