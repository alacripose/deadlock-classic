import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(Path(__file__).resolve().parent))
from read_aloud import read_aloud_issues

BANNED_WORDS = {
    "actually", "basically", "bespoke", "best-in-class", "carefully", "comprehensive",
    "crucial", "curated", "cutting-edge", "delve", "dive", "easily", "effortless",
    "elevate", "embark", "empower", "extremely", "foster", "game-changer", "harness",
    "highly", "holistic", "innovative", "intentionally", "intricate", "landscape",
    "leverage", "literally", "meticulous", "myriad", "navigate", "optimize", "paradigm",
    "pivotal", "plethora", "powerful", "profound", "purposefully", "quickly", "really",
    "realm", "remarkable", "revolutionary", "robust", "seamless", "simply",
    "state-of-the-art", "streamline", "synergize", "synergy", "tapestry", "testament",
    "thoughtfully", "transformative", "truly", "underscore", "underscores", "unleash",
    "unlock", "unparalleled", "utilize", "very", "vibrant", "world-class",
}

BANNED_PHRASES = {
    "a testament to", "a variety of", "a wide range of", "and more", "and much more",
    "at its core", "at the end of the day", "dive into", "embark on",
    "everything you need", "if you want to", "if you're looking", "in order to",
    "in the landscape", "in the realm of", "in today's", "is not just", "isn't just",
    "it is important to note", "it is worth noting", "it's important to note",
    "it's worth noting", "little more than", "more than just", "needless to say",
    "not just", "not only", "not only that", "note that", "please note",
    "so that you can", "so you can", "the fact that", "the key is", "this is where",
    "we have got", "we've got", "when it comes to", "whether you",
    "without having to", "you will find", "you'll find",
}

VOICE = ("you can", "lets you", "use this to", "this will", "so you")


def targets():
    return [
        ROOT / "README.md",
        ROOT / "AGENTS.md",
        *sorted((ROOT / "docs").glob("*.md")),
        ROOT / "site" / "index.html",
    ]


def strip_html(text):
    text = re.sub("(?is)<code[^>]*>.*?</code>", " ", text)
    text = re.sub("(?is)<pre[^>]*>.*?</pre>", " ", text)
    text = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", text)
    text = re.sub(r"(?s)<[^>]+>", "\n", text)
    return text


def plain_lines(text, html):
    if html:
        text = strip_html(text)
    lines = []
    fenced = False
    fenced_fixture = False
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if line.startswith("```"):
            fenced = not fenced
            continue
        if "family-permanent-fixture:begin" in line or "family-project-audit:begin" in line:
            fenced_fixture = True
        if fenced_fixture:
            if "family-permanent-fixture:end" in line or "family-project-audit:end" in line:
                fenced_fixture = False
            continue
        if fenced or not line:
            continue
        if line.startswith("|") or line.startswith("#"):
            continue
        line = re.sub(r"`[^`]*`", " ", line)
        line = line.replace("**", "").replace("__", "")

        line = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", line)
        line = re.sub(r"<[^>]+>", " ", line)
        line = " ".join([part for part in line.split() if not part.startswith("http") and not part.startswith("www.")])
        line = line.replace("*", "")
        line = line.replace(" .", ".").replace(" ,", ",")
        line = line.replace(" ;", ";").replace(" :", ":")
        if line.strip():
            lines.append((number, line.strip()))
    return lines


def findings(path):
    text = path.read_text(encoding="utf-8")
    html = path.suffix.lower() in (".html", ".htm")
    found = []
    for number, line in plain_lines(text, html):
        low = line.lower()
        if "\u2014" in line:
            found.append((number, "em-dash", line[:70]))
        if ";" in line:
            found.append((number, "semicolon", line[:70]))
        for word in sorted(BANNED_WORDS):
            if re.search(r"\b" + re.escape(word) + r"\b", low):
                found.append((number, "word: " + word, line[:70]))
        for phrase in sorted(BANNED_PHRASES):
            if phrase in low:
                found.append((number, "phrase: " + phrase, line[:70]))
        for phrase in VOICE:
            if phrase in low:
                found.append((number, "voice: " + phrase, line[:70]))
        for sentence in re.split(r"(?<=[.!?])\s+", line):
            words = sentence.split()
            if len(words) > 18:
                found.append((number, "sentence-budget %d" % len(words), sentence[:70]))
        for code, detail in read_aloud_issues(line, tokens=False):
            found.append((number, code, detail))
    return found


def main():
    total = 0
    files = 0
    for path in targets():
        if not path.is_file():
            continue
        files += 1
        for number, rule, excerpt in findings(path):
            total += 1
            print("%s:%d: %s: %s" % (path.name, number, rule, excerpt))
    print("prose files=%d findings=%d" % (files, total))
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
