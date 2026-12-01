#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def rows(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def tests() -> int:
    return sum(path.read_text(encoding="utf-8").count("def test_")
               for path in sorted((ROOT / "tests").glob("test_*.py")))


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    copy = json.loads((ROOT / "site" / "landing-copy.json").read_text(encoding="utf-8"))
    reading = copy["reading"]
    gate = copy.get("gate", {})
    ledger = rows(ROOT / "runlogs" / "cua-devkit" / "ledger.jsonl")
    audit_path = ROOT / "logs" / "records" / "family-audit-2026-12-01.json"
    audit = json.loads(audit_path.read_text(encoding="utf-8")) if audit_path.is_file() else {}
    collisions = rows(ROOT / "logs" / "authority" / "2026-12-01-landing-devkit-collisions.jsonl")
    sync_path = ROOT / "logs" / "records" / "devkit-sync-after.json"
    first_path = ROOT / "logs" / "records" / "devkit-sync.json"
    sync = json.loads(sync_path.read_text(encoding="utf-8")) if sync_path.is_file() else {}
    first = json.loads(first_path.read_text(encoding="utf-8")) if first_path.is_file() else {}
    ledger_lines = "\n".join(
        f"| `{row.get('code')}` | {row.get('at')} | {row.get('state', '')} | `{row.get('digest', '')}` |"
        for row in ledger)
    collision_lines = "\n".join(
        f"| `{row.get('code')}` | {row.get('state', '')} | {row.get('detail', '')[:120]} |"
        for row in collisions)
    body = f"""# Landing page through the family devkit

The Deadlock Classic landing page is generated, not hand-authored. `site/landing.json` holds the
facts, `tools/landing.py` renders every sentence, and `python -m classic.cli devkit page` carries
the machine reading over the kit's signed driver. The family prose registers run inside the build.

## Evidence

| Fact | Value |
|---|---|
| Build digest | `{copy.get('build')}` |
| Prose seal | `{copy.get('prose')}` |
| Devkit prose seal | `{gate.get('seal')}` |
| Prose findings | {len(gate.get('problems', []))} |
| Tests | {tests()} |
| Host | `{reading.get('host')}` |
| Virtualisation | `{reading.get('virt')}` |
| Axis HTTP | `{reading.get('axis')}` |
| Display | `{reading.get('display')} {reading.get('resolution')}` |
| Driver TLS | `{reading.get('tls')}` |
| Driver task | `{reading.get('task')}` |
| Family audit | `{audit.get('state', 'not run')}` `{audit.get('digest', '')}` |
| Audit Debian stale | {audit.get('debian_stale', 'not run')} |
| Devkit drift | {sync.get('drift', 'not checked')} |

### Devkit ledger

| Code | At | State | Digest |
|---|---|---|---|
{ledger_lines}

### Axis ticket

- Ticket `desktop-cua-node:ticket:508`, action `tools.list`, scope `device`.
- Carried act task `task-0638`, TLS true, call digest `blake3:28acd4d2d4c5e9ce2490895c13525a0f52cd22829df06c5f1d79dbe8ec49b92b`.
- The act read `hostname` and `systemd-detect-virt` on the host. The command exit 1 is
  `systemd-detect-virt` reporting no virtualisation, not a transport failure.

### Devkit sync

- Desktop kit and Debian kit compared over the signed driver. Drift: {sync.get('drift', 'not checked')}.
- Files written to the Debian kit: {[row.get('file') for row in first.get('written', [])]}.

### Page files

- `site/index.html`, `site/landing.json`, `site/landing-copy.json`
- `site/contour.js`, `site/contour.json`, `site/controls.css` from the popit-shell pins
- `tools/landing.py`, `classic/devkit.py`, `popit-shell/tools/cua_devkit/prose.py`

## Verification

```sh
python -m classic.cli devkit page
python tools/landing.py --check
python -m unittest discover -q
python probes/family_project_audit.py check
```

## Recorded collisions

| Code | State | Detail |
|---|---|---|
{collision_lines}

## Limits

The probe is a non-authoritative devkit act. The Axis ticket was issued and carried, but no
Debian mutation is claimed. The page's machine reading is the host's own signed-driver answer.
"""
    if "--out" in args:
        target = Path(args[args.index("--out") + 1])
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding="utf-8")
    print(body)
    return 0


if __name__ == "__main__":
    sys.exit(main())
