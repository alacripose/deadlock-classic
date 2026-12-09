import re

REPEAT = re.compile("[A-Za-z0-9']+")
SYMBOL = re.compile("[@&*{}|~^=]")
SPACING = re.compile("[ ]+[,.;:!?]")
PUNCT = re.compile("[;!?,][A-Za-z]")
CAP = re.compile("[.][A-Z]")
TOKEN = re.compile("[A-Za-z]+[0-9][A-Za-z0-9]*")
PAIRS = (("(", ")"), ("[", "]"), ("{", "}"))


def repeated_words(text):
    found = []
    matches = list(REPEAT.finditer(text))
    for index in range(1, len(matches)):
        current = matches[index]
        previous = matches[index - 1]
        if current.group(0).lower() != previous.group(0).lower():
            continue
        if len(current.group(0)) < 2:
            continue
        gap = text[previous.end():current.start()]
        if gap.strip():
            continue
        found.append({"code": "read-aloud: repeated-word", "detail": current.group(0)})
    return found


def read_aloud_issues(text, tokens=True):
    found = list(repeated_words(text))
    for opener, closer in PAIRS:
        if text.count(opener) != text.count(closer):
            found.append({"code": "read-aloud: unbalanced", "detail": opener + closer})
    for match in SYMBOL.finditer(text):
        found.append({"code": "read-aloud: symbol", "detail": match.group(0)})
    for match in SPACING.finditer(text):
        found.append({"code": "read-aloud: spacing", "detail": repr(match.group(0))})
    if tokens:
        for match in TOKEN.finditer(text):
            found.append({"code": "read-aloud: token", "detail": match.group(0)})
    for match in PUNCT.finditer(text):
        found.append({"code": "read-aloud: punctuation", "detail": match.group(0)})
    for match in CAP.finditer(text):
        found.append({"code": "read-aloud: punctuation", "detail": match.group(0)})
    return [(item["code"], item["detail"]) for item in found]


def read_aloud_refusal(text):
    issues = read_aloud_issues(text)
    if not issues:
        return None
    return {"refusal": "read-aloud-refused", "codes": sorted({code for code, detail in issues}), "count": len(issues)}
