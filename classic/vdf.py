import re

_TOKEN = re.compile(r'(?P<string>"(?:\\.|[^"\\])*")|(?P<open>\{)|(?P<close>\})')
_ESCAPES = {"\\": "\\", '"': '"', "n": "\n", "t": "\t"}


def unescape(raw):
    out = []
    index = 0
    while index < len(raw):
        char = raw[index]
        if char == "\\" and index + 1 < len(raw):
            out.append(_ESCAPES.get(raw[index + 1], raw[index + 1]))
            index += 2
            continue
        out.append(char)
        index += 1
    return "".join(out)


def parse(text):
    tokens = []
    for match in _TOKEN.finditer(text):
        kind = match.lastgroup
        raw = match.group()
        if kind == "string":
            tokens.append(("string", unescape(raw[1:-1])))
        else:
            tokens.append((kind, raw))
    index = 0

    def read_object(depth):
        nonlocal index
        result = {}
        while index < len(tokens):
            kind, value = tokens[index]
            if kind == "close":
                index += 1
                return result
            if kind != "string":
                raise ValueError("expected key at token %d" % index)
            key = value
            index += 1
            if index >= len(tokens):
                raise ValueError("missing value for %s" % key)
            kind, value = tokens[index]
            if kind == "open":
                index += 1
                result[key] = read_object(depth + 1)
            elif kind == "string":
                result[key] = value
                index += 1
            else:
                raise ValueError("unexpected token for %s" % key)
        if depth:
            raise ValueError("unclosed object")
        return result

    if not tokens:
        return {}
    if tokens[0][0] == "open":
        index += 1
    return read_object(0)
