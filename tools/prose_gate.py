"""The old entry point, kept as a name. It delegates to tools/prose_check.py.

No rule is restated here. The family gate of record is the only detector.
"""
from __future__ import annotations

from prose_check import main

if __name__ == "__main__":
    raise SystemExit(main())
