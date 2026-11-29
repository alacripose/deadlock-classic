import argparse
import hashlib
import inspect
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from classic import vpk


def digest(path):
    reader = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            reader.update(block)
    return reader.hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--game", required=True)
    parser.add_argument("--dist", default="dist/deadlock_classic_dir.vpk")
    parser.add_argument("--name", default="pak03")
    args = parser.parse_args()
    game = Path(args.game)
    addons = game / "game" / "citadel" / "addons"
    dist = Path(args.dist)
    target = addons / (args.name + "_dir.vpk")
    legacy = addons / "deadlock_classic_dir.vpk"
    checks = {
        "engine_name": args.name == "pak03",
        "default_name": inspect.signature(vpk.install).parameters["name"].default == "pak03",
        "target_present": target.is_file(),
        "legacy_absent": not legacy.exists(),
        "dist_present": dist.is_file(),
    }
    if target.is_file():
        checks["target_bytes"] = target.stat().st_size
        checks["target_sha256"] = digest(target)
    if dist.is_file():
        checks["dist_sha256"] = digest(dist)
    if target.is_file() and dist.is_file():
        checks["digest_match"] = checks["target_sha256"] == checks["dist_sha256"]
    ok = all(
        value
        for key, value in checks.items()
        if key not in ("target_bytes", "target_sha256", "dist_sha256")
    )
    body = {
        "schema": "deadlock-classic.vpk-engine-name/1",
        "ok": ok,
        "game": str(game),
        "target": str(target),
        "checks": checks,
    }
    print(json.dumps(body, indent=2))
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
