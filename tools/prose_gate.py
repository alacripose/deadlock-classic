import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

BANNED = ("seamless", "leverage", "unleash", "elevate", "empower", "robust",
          "cutting-edge", "game-changing", "revolutionize", "delve", "tapestry",
          "myriad", "plethora", "holistic", "paradigm", "meticulous", "utilize",
          "facilitate", "synergy", "streamline", "world-class", "best-in-class")
PHRASES = ("a testament to", "it is important to note", "it is worth noting",
           "in order to", "the fact that", "when it comes to", "at the end of the day")
CODE = re.compile("`[^`]*`")
REPEAT = re.compile("[A-Za-z0-9']+")
SYMBOL = re.compile("[@&*{}|~^=]")
SPACING = re.compile("[ ]+[,.;:!?]")
PUNCT = re.compile("[;!?,][A-Za-z]")
CAP = re.compile("[.][A-Z]")
PAIRS = (("(", ")"), ("[", "]"), ("{", "}"))
SENTENCES = re.compile("[.!?][ ]")


def targets():
    out = [ROOT / "README.md", ROOT / "AGENTS.md"]
    docs = ROOT / "docs"
    if docs.is_dir():
        out.extend(sorted(docs.glob("*.md")))
    site = ROOT / "site" / "index.html"
    if site.is_file():
        out.append(site)
    return [path for path in out if path.is_file()]


def strip_html(text):
    text = re.sub("(?is)<(script|style|code|pre)[^>]*>.*?</(script|style|code|pre)>", " ", text)
    return re.sub("(?s)<[^>]+>", " ", text)


def plain(path):
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix.lower() in (".html", ".htm"):
        text = strip_html(text)
    lines = []
    fenced = False
    fixture = False
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip()
        if line.strip().startswith("```"):
            fenced = not fenced
            continue
        # The permanent fixture is the owner's own text. tools/prose_check.py already
        # exempts it by these two markers, and one rule with two answers is not a rule:
        # this gate reads the same block the other gate reads.
        if "family-permanent-fixture:begin" in line or "family-project-audit:begin" in line:
            fixture = True
        if fixture:
            if "family-permanent-fixture:end" in line or "family-project-audit:end" in line:
                fixture = False
            continue
        if fenced or not line.strip():
            continue
        if line.lstrip().startswith("|"):
            continue
        lines.append((number, line))
    return lines


EMPHASIS = re.compile(r"\*\*|__|(?<![\w*\"\u201c])[*_](?=[\w*\"\u201c])|(?<=[\w*\"\u201d])[*_](?![\w*\"\u201d])")


def spoken_text(line):
    """The line as a person would say it.

    A code span is not spoken, and markdown emphasis is formatting rather than
    punctuation. Measured before this: the old scan replaced a code span with the word
    `code` and then refused the space the replacement itself put before the full stop,
    so `pak03_dir.vpk`. produced `read-aloud: spacing ' .'` on a line with no space in
    it, and `**bold**` produced `read-aloud: symbol *`.
    """
    text = CODE.sub("", line)
    text = EMPHASIS.sub("", text)
    return " ".join(text.split())


def read_aloud(text, line=None):
    # Read-aloud spacing, punctuation and capitals are read from the line as written. A
    # substituted span cannot invent a fault that the sentence does not carry.
    source = line if line is not None else text
    found = []
    matches = list(REPEAT.finditer(text))
    for index in range(1, len(matches)):
        current = matches[index]
        previous = matches[index - 1]
        if current.group(0).lower() != previous.group(0).lower() or len(current.group(0)) < 2:
            continue
        if text[previous.end():current.start()].strip():
            continue
        found.append(("read-aloud: repeated-word", current.group(0)))
    for opener, closer in PAIRS:
        if text.count(opener) != text.count(closer):
            found.append(("read-aloud: unbalanced", opener + closer))
    for match in SYMBOL.finditer(text):
        found.append(("read-aloud: symbol", match.group(0)))
    for match in SPACING.finditer(source):
        found.append(("read-aloud: spacing", repr(match.group(0))))
    for match in PUNCT.finditer(source):
        found.append(("read-aloud: punctuation", match.group(0)))
    for match in CAP.finditer(source):
        found.append(("read-aloud: punctuation", match.group(0)))
    return found


def findings(path):
    out = []
    for number, line in plain(path):
        spoken = spoken_text(line)
        low = spoken.lower()
        if ";" in spoken:
            out.append((number, "semicolon", line.strip()[:90]))
        if "\u2014" in spoken or "\u2013" in spoken:
            out.append((number, "dash", line.strip()[:90]))
        for word in BANNED:
            if re.search("(^|[^a-z])" + re.escape(word) + "([^a-z]|$)", low):
                out.append((number, "word: " + word, line.strip()[:90]))
        for phrase in PHRASES:
            if phrase in low:
                out.append((number, "phrase: " + phrase, line.strip()[:90]))
        for code, detail in read_aloud(spoken, line):
            out.append((number, code + " " + detail, line.strip()[:90]))
        for sentence in SENTENCES.split(spoken.strip()):
            count = len(sentence.split())
            if count > 18:
                out.append((number, "sentence %d words" % count, sentence.strip()[:90]))
    return out


def main():
    files = 0
    total = 0
    for path in targets():
        files += 1
        for number, rule, text in findings(path):
            total += 1
            print("%s:%d: %s: %s" % (path.relative_to(ROOT).as_posix(), number, rule, text))
    print("prose-gate files=%d findings=%d" % (files, total))
    return 1 if total else 0


if __name__ == "__main__":
    raise SystemExit(main())