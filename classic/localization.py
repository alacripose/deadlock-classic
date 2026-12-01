import re
import shutil
from pathlib import Path

from .errors import Refusal
from .vdf import unescape

_TOKEN_LINE = re.compile(r'^\s*"([^"]+)"\s+"(.*)"\s*$')


def read_text(path):
    path = Path(path)
    raw = path.read_bytes()
    if raw.startswith(b"\xff\xfe"):
        return raw[2:].decode("utf-16-le")
    if raw.startswith(b"\xfe\xff"):
        return raw[2:].decode("utf-16-be")
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8", errors="replace")
    return raw.decode("utf-8", errors="replace")


def tokens(reference):
    path = Path(reference)
    files = [path] if path.is_file() else english_files(path)[1]
    found = {}
    for path in files:
        for line in read_text(path).splitlines():
            stripped = line.lstrip()
            if stripped.startswith("//"):
                continue
            match = _TOKEN_LINE.match(line)
            if match:
                found[match.group(1)] = unescape(match.group(2))
    return found


def quote(value):
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def insert_token(text, token, value):
    marker = text.find('"Tokens"')
    start = text.find("{", marker)
    if marker < 0 or start < 0:
        raise Refusal("localization-tokens", "localization Tokens block is missing")
    depth = 0
    index = start
    while index < len(text):
        char = text[index]
        if char == '"':
            index += 1
            while index < len(text):
                if text[index] == "\\":
                    index += 2
                    continue
                if text[index] == '"':
                    break
                index += 1
        elif char == "/" and index + 1 < len(text) and text[index + 1] == "/":
            end = text.find("\n", index)
            index = len(text) if end < 0 else end
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                line = '\t\t"' + token + '"\t\t"' + quote(value) + '"\n'
                return text[:index] + line + text[index:]
        index += 1
    raise Refusal("localization-tokens", "localization Tokens block is unclosed")


def stage_targeted(reference, stock, target, relative="citadel_heroes/citadel_heroes_english.txt", keys=None):
    values = tokens(reference)
    if keys is not None:
        selected = set(keys)
        values = {key: value for key, value in values.items() if key in selected}
    stock = Path(stock) / relative
    if not stock.is_file():
        raise Refusal("localization-stock-absent", "target localization file is missing", path=str(stock))
    text = read_text(stock)
    lines = text.splitlines(True)
    replaced = 0
    uncommented = 0
    added = 0
    for token, value in values.items():
        active = None
        comment = None
        for index, line in enumerate(lines):
            stripped = line.lstrip()
            prefix = stripped.startswith("//")
            candidate = stripped[2:].lstrip() if prefix else stripped
            if not candidate.startswith('"' + token + '"'):
                continue
            if prefix:
                comment = (index, line)
            else:
                active = (index, line)
        if active:
            index, line = active
            indent = line[: len(line) - len(line.lstrip())]
            ending = line[len(line.rstrip("\r\n")):]
            lines[index] = indent + '"' + token + '"\t\t"' + quote(value) + '"' + ending
            replaced += 1
        elif comment:
            index, line = comment
            indent = line[: len(line) - len(line.lstrip())]
            body = line.lstrip()[2:].lstrip()
            ending = line[len(line.rstrip("\r\n")):]
            lines[index] = indent + body.rstrip("\r\n") + ending
            uncommented += 1
        else:
            text = "".join(lines)
            text = insert_token(text, token, value)
            lines = text.splitlines(True)
            added += 1
    target = Path(target)
    if target.exists():
        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink()
    destination = target / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text("".join(lines), encoding="utf-8-sig")
    return {
        "reference": str(reference),
        "stock": str(stock),
        "target": str(destination),
        "files": 1,
        "bytes": destination.stat().st_size,
        "tokens": len(values),
        "replaced": replaced,
        "uncommented": uncommented,
        "added": added,
    }


def english_files(reference):
    root = Path(reference)
    if not root.is_dir():
        raise Refusal("localization-absent", "localization reference is missing", path=str(root))
    files = sorted(path for path in root.rglob("*_english.txt") if path.is_file())
    if not files:
        raise Refusal("localization-empty", "no English localization files were found", path=str(root))
    return root, files


def stage(reference, target):
    root, files = english_files(reference)
    target = Path(target)
    if target.exists():
        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink()
    target.mkdir(parents=True, exist_ok=True)
    copied = 0
    size = 0
    for source in files:
        destination = target / source.relative_to(root)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        copied += 1
        size += destination.stat().st_size
    return {
        "reference": str(root),
        "target": str(target),
        "files": copied,
        "bytes": size,
    }
