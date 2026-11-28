import json
import os
from pathlib import Path

APP_ID = 1422450
ROOT = Path(__file__).resolve().parent.parent


def config_path(explicit=None):
    if explicit:
        return Path(explicit).expanduser()
    env = os.environ.get("DEADLOCK_CLASSIC_CONFIG")
    if env:
        return Path(env).expanduser()
    local = ROOT / "classic.json"
    if local.is_file():
        return local
    return None


def load(explicit=None):
    target = config_path(explicit)
    if target is None:
        return {}
    if not target.is_file():
        raise FileNotFoundError(str(target))
    body = json.loads(target.read_text(encoding="utf-8"))
    if not isinstance(body, dict):
        raise ValueError("config must be a JSON object")
    return body


def get(data, key, default=None):
    value = data.get(key, default)
    return value
