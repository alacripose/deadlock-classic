import re
import time
from pathlib import Path

from . import chatbridge

CHAT_LINE = re.compile(
    r"^\[(?P<channel>All Chat|Team Chat)\]\[(?P<name>.+?) \((?P<id>-?\d+)\)\]: (?P<text>.*)$"
)
BOT_NAME = re.compile(r"^bot", re.IGNORECASE)
SCHEMA = "deadlock-classic.chat-log/1"


def slug(name):
    cleaned = "".join(ch for ch in str(name).lower() if ch.isascii() and (ch.isalnum() or ch in "_-"))
    return cleaned or "bot"


def parse_line(line):
    """Turn one engine chat line into an inbox row, or None."""
    match = CHAT_LINE.match(str(line).strip())
    if not match:
        return None
    name = match.group("name").strip()
    text = match.group("text").strip()
    if not name or not text:
        return None
    slot = int(match.group("id"))
    bot = bool(BOT_NAME.match(name))
    return {
        "schema": SCHEMA,
        "channel": match.group("channel"),
        "source_name": name,
        "speaker": f"bot:{slug(name)}" if bot else "player",
        "slot": slot,
        "text": text,
        "all_chat": match.group("channel") == "All Chat",
    }


def tail(path, offset=0):
    """Read complete chat lines appended after offset; return rows and the new offset."""
    path = Path(path)
    if not path.is_file():
        return [], offset
    with open(path, "rb") as handle:
        handle.seek(offset)
        data = handle.read()
    if not data:
        return [], offset
    cut = data.rfind(b"\n") + 1
    if cut <= 0:
        return [], offset
    rows = [parse_line(line) for line in data[:cut].decode("utf-8", "replace").splitlines()]
    return [row for row in rows if row], offset + cut


def ingest(rows, root, resident_id, match_id=None, self_name=None):
    """Learn every chat row that did not come from the civilian itself."""
    mine = str(self_name).casefold() if self_name else None
    kept = [row for row in rows if not (mine and row["source_name"].casefold() == mine)]
    return chatbridge.ingest_rows(root, resident_id, kept, match_id=match_id)


def follow(path, root, resident_id, match_id=None, poll_s=1.0, on_batch=None,
           self_name=None, from_end=False):
    target = Path(path)
    offset = target.stat().st_size if (from_end and target.is_file()) else 0
    while True:
        rows, offset = tail(target, offset)
        if rows:
            result = ingest(rows, root, resident_id, match_id=match_id, self_name=self_name)
            if on_batch:
                on_batch(result)
        time.sleep(max(0.1, float(poll_s)))
