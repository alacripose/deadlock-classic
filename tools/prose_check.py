"""Delegate to the family gate of record, and keep its findings off a document's frames.

The old copy checked eight files and skipped `docs/probes/**`, so a document the owner could
see failing passed here. This wrapper reads the pinned gate CI fetches, or the family checkout
on the owner's machine, and runs it over every prose surface the repository tracks. A missing
gate is `prose-checker-absent`, a refusal, never a pass.

One rule lives here, and only because the pinned gate has not learned it yet: a document frame
is not prose. A ticket carries its evidence in an indented block or between ``` markers, and the
gate reads that block as a paragraph, so the frame's bytes came back as `number-unsourced` and
`read-aloud: symbol`. This wrapper marks the frame lines of every document it reads and drops a
finding on one of them, counting each drop in the report as `masked`. No other finding is touched,
so a prose line that carries a bare number still fails.

    python tools/prose_check.py
    python tools/prose_check.py --paths tickets/TICKET-0003.md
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


def frame_lines(path: pathlib.Path) -> set:
    """The 1-based line numbers a document holds as a code or evidence frame."""
    marked, fenced = set(), False
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return marked
    for number, raw in enumerate(text.splitlines(), 1):
        if raw.strip().startswith("```"):
            fenced = not fenced
            marked.add(number)
            continue
        if fenced or raw.startswith("\t") or raw.startswith("    "):
            marked.add(number)
    return marked


def masks(paths) -> dict:
    return {path.resolve(): frame_lines(path) for path in paths
            if path.suffix.lower() in (".md", ".txt")}


def mask_for(made, name):
    target = pathlib.Path(str(name))
    if not target.is_absolute():
        target = pathlib.Path.cwd() / target
    try:
        return made.get(target.resolve())
    except OSError:
        return None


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
        made = masks(paths)
        kept, masked = [], 0
        for row in hits:
            lines = mask_for(made, row.get("file"))
            if lines and row.get("line") in lines:
                masked += 1
                continue
            kept.append(row)
        report = {"prose_files": len(paths), "prose_strings": seen,
                  "findings": len(kept), "masked": masked,
                  "state": "pass" if not kept else "refused", "sample": kept[:20]}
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
