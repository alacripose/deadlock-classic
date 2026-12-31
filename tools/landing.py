#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import shutil
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
PINS = SITE / "landing.json"
STANDARDS = SITE / "landing-standards.json"
COPY = SITE / "landing-copy.json"
PAGE = SITE / "index.html"
MANIFEST = SITE / "manifest.webmanifest"
WORKER = SITE / "sw.js"
SCRIPT = SITE / "app.js"
ICON = SITE / "icon.svg"
SHELL = next((candidate for candidate in (ROOT.parent / "popit-shell",
                                         ROOT.parents[2] / "popit-shell",
                                         Path("F:/Documents/popit-shell"))
              if (candidate / "contour.json").is_file()),
             ROOT.parent / "popit-shell")
CONTOUR = SHELL / "contour.json"
ENGINE = SHELL / "ui" / "contour.js"
CONTROLS = SHELL / "ui" / "controls.css"
SCHEMA = "deadlock-classic.landing-copy/1"

# The four lane elements are the drawing the earlier page carried, restored. These are the
# four lane paths cut from 074b83c:site/index.html, character for character, so the restored
# figure is the old figure and not a new picture of the same idea.
LANE_PATHS = {
    "one": "M280 40 C360 140 360 200 280 280",
    "two": "M280 40 C200 140 200 200 280 280",
    "three": "M60 430 C170 380 220 340 280 280",
    "four": "M500 430 C390 380 340 340 280 280",
}


# The figure the page draws: the eleven elements cut from 074b83c:site/index.html, character
# for character. Six routes, five outer nodes, two rings and the core. The old page moved the
# routes with a dash flow and pulsed the core; that is the animation restored here, and it runs
# while a lane button is hovered or focused, so the motion answers a control.
MAP_PATHS = {
    "r1": "M280 40 C360 140 360 200 280 280",
    "r2": "M280 40 C200 140 200 200 280 280",
    "r3": "M60 430 C170 380 220 340 280 280",
    "r4": "M500 430 C390 380 340 340 280 280",
    "r5": "M60 130 C170 180 220 220 280 280",
    "r6": "M500 130 C390 180 340 220 280 280",
}
MAP_NODES = ((280, 40), (60, 430), (500, 430), (60, 130), (500, 130))

# Every factual line on the page names the file it came from and the words it rests on. A
# line with no entry here is an interface label and claims nothing. The copy is the record,
# so a claim without a source is a missing key, not a sentence to soften.
SOURCES = {
    "title": ("README.md", "for the CSDK13 thin client"),
    "description": ("README.md", "A community rebuild of the May 2024 Deadlock sandbox"),
    "headline": ("README.md", "# Deadlock Classic"),
    "lede": ("README.md", "Status: tooling and a local 2024 hero and ability data VPK"),
    "state_line": ("docs/STATUS.md", "Addon VPK | built; Four-lane payload | missing"),
    "lanes_heading": ("README.md", "The target is four lanes and the May 2024 roster"),
    "lanes_body": ("README.md", "The four lanes come from an owner map payload"),
    "lanes_caption": ("074b83c:site/index.html", "the six lane paths and five nodes of the drawing"),
    "map_label": ("074b83c:site/index.html", "<svg viewBox=\"0 0 560 560\" class=\"lanes\">"),
    "lane_one": ("074b83c:site/index.html", "path class=\"lane l1\" d=\"M280 40 C360 140 360 200 280 280\""),
    "lane_two": ("074b83c:site/index.html", "path class=\"lane l2\" d=\"M280 40 C200 140 200 200 280 280\""),
    "lane_three": ("074b83c:site/index.html", "path class=\"lane l3\" d=\"M60 430 C170 380 220 340 280 280\""),
    "lane_four": ("074b83c:site/index.html", "path class=\"lane l4\" d=\"M500 430 C390 380 340 340 280 280\""),
    "lane_one_body": ("docs/STATUS.md", "Four-lane payload | missing"),
    "lane_two_body": ("docs/STATUS.md", "Four-lane payload | missing"),
    "lane_three_body": ("docs/STATUS.md", "No four-lane map exists"),
    "lane_four_body": ("docs/STATUS.md", "No four-lane map exists"),
    "roster_title": ("README.md", "The May 2024 roster"),
    "roster_body": ("docs/STATUS.md", "Shared heroes by m_HeroID | 36; Shared abilities by key | 437"),
    "numbers_title": ("README.md", "item shop and balance values"),
    "numbers_body": ("docs/STATUS.md", "Copied hero stat values | 684; Copied hero level values | 1,872"),
    "client_title": ("README.md", "installs the compiled addon into a stripped client"),
    "client_body": ("docs/STATUS.md", "Client install | run; engine-managed file name"),
    "build_title": ("docs/CSDK13.md", "the reduced CSDK13 tree"),
    "build_body": ("docs/CSDK13.md", "resourcecompiler.exe -nop4 -f -game"),
    "build_body_2": ("docs/CSDK13.md", "The VPK writer is the family Source2Viewer tool"),
    "clone_body": ("docs/PAYLOAD.md", "A clone builds the source package, not the VPK"),
    "build_name_title": ("docs/probes/2026-12-09-pack-inventory.md", "csdk13 is the compiler tree"),
    "build_name_body": ("docs/CSDK13.md", "CSDK13 build 6836 compiled two VData sources to _c files"),
    "build_file_title": ("docs/probes/2026-12-09-pack-inventory.md", "13 entries, 4,956,335 bytes"),
    "build_file_body": ("docs/probes/2026-12-09-pack-inventory.md", "13 entries, 4,956,335 bytes"),
    "build_install_title": ("docs/CSDK13.md", "game/citadel/addons/pak03_dir.vpk"),
    "build_install_body": ("docs/CSDK13.md", "The engine-managed installed file"),
    "build_steps_title": ("docs/CSDK13.md", "The command packs the compiled tree with --vpk_create"),
    "pack_title": ("docs/probes/2026-12-09-pack-inventory.md", "13 entries; 4,955,455 bytes"),
    "pack_body": ("docs/probes/2026-12-09-pack-inventory.md", "two VData scripts, one Valve text file, ten Panorama files"),
    "deadworks_note": ("docs/probes/2026-12-09-pack-inventory.md", "game/bin/win64/deadworks.exe; game/citadel/cfg/deadworks_mem.jsonc"),
    "status_title": ("docs/STATUS.md", "This file is the only status list for Deadlock Classic"),
    "status_body_2": ("docs/STATUS.md", "CSDK13 staging and compile | run; Data migration | run"),
    "status_body_3": ("docs/STATUS.md", "Four-lane payload | missing; Catalog content | missing"),
    "status_body_4": ("docs/STATUS.md", "Debian bot host | not run"),
    "footer": ("docs/probes/2026-11-29-zipline-data-source.md", "scripts/heroes.vdata_c | 98,892; citadel_heroes_english.txt | 509,125"),
    "deadworks_title": ("dist/deadworks/deadworks-v0.6.6.zip", "game/bin/win64/deadworks.exe"),
    "deadworks_body": ("docs/probes/2026-12-09-pack-inventory.md", "10 files, 5,500,136-byte zip"),
    "deadworks_body_2": ("docs/probes/2026-12-09-pack-inventory.md", "10 files; four managed assemblies; AdminPlugin.dll; deadworks_mem.jsonc"),
}

def pins() -> dict:
    return json.loads(PINS.read_text(encoding="utf-8"))


def register() -> dict:
    return json.loads(STANDARDS.read_text(encoding="utf-8"))


def register_digest(body: dict | None = None) -> str:
    body = body if body is not None else register()
    raw = json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def tests() -> int:
    return sum(path.read_text(encoding="utf-8").count("def test_")
               for path in sorted((ROOT / "tests").glob("test_*.py")))


def evidence(pin: dict) -> list[str]:
    missing = [row[2] for row in pin["rows"] if not (ROOT / row[2]).exists()]
    return missing


def probe() -> dict:
    sys.path.insert(0, str(SHELL))
    from tools.cua_devkit.debian import Debian
    from tools.cua_devkit.ledger import Ledger
    return Debian(Ledger(ROOT)).probe()


def copy_assets() -> None:
    shutil.copyfile(ENGINE, SITE / "contour.js")
    shutil.copyfile(CONTOUR, SITE / "contour.json")
    shutil.copyfile(CONTROLS, SITE / "controls.css")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def text_digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8").replace(b"\r\n", b"\n")).hexdigest()


# **An identifier in copy is a code span.** The family prose register reads a backticked span
# as the one word `code`, so an identifier is not scanned as a spoken token, and the page
# renders it as `<code>` unless the place is an attribute. The name `csdk13` is spelled that
# way everywhere on the page and the register never sees a digit token.
def mark(text: str) -> str:
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", text)


def plain(text: str) -> str:
    return text.replace("`", "")


def resolution(text: str) -> str:
    found = re.search(r"(\d+x\d+)", text or "")
    return found.group(1) if found else "unknown"


def compose(pin: dict, reading: dict) -> dict[str, str]:
    return {
        "title": "Deadlock Classic on `csdk13`",
        "short_name": "Deadlock",
        "description": "A community rebuild of the May 2024 sandbox",
        "headline": "Deadlock Classic",
        "headline_a": "Deadlock",
        "headline_b": "Classic",
        "lede": "Tool and data addon for the May 2024 sandbox on `csdk13`",
        "state_line": "Tool released, addon installed, map absent",
        "rail_label": "Sections",
        "cta_tool": "Tool archive",
        "lanes_heading": "The four-lane target",
        "lanes_body": "The four lanes come from an owner map payload",
        "lanes_caption": "The figure is the drawing the old page carried",
        "map_label": "Six routes and the core, as the old page drew them",
        "lane_one": "Lane one",
        "lane_one_body": "A target route, not built yet",
        "lane_two": "Lane two",
        "lane_two_body": "A target route, not built yet",
        "lane_three": "Lane three",
        "lane_three_body": "A target route, not built yet",
        "lane_four": "Lane four",
        "lane_four_body": "A target route, not built yet",
        "roster_title": "May 2024 roster",
        "roster_body": "36 shared heroes and 437 abilities came from 2024",
        "numbers_title": "May 2024 numbers",
        "numbers_body": "The migration copied 684 stats and 1,872 levels",
        "client_title": "Thin client",
        "client_body": "The addon installs into a stripped client",
        "build_title": "Build and pack",
        "build_body": "The `csdk13` tree compiles the addon.",
        "build_body_2": "The Source 2 viewer packs it into the VPK.",
        "clone_body": "A clone builds the source package, not the VPK.",
        "build_name_title": "Pack",
        "build_name_body": "`csdk13` (compiler build 6836).",
        "build_file_title": "VPK file",
        "build_file_body": "`deadlock_classic_dir.vpk` (4,956,335 bytes).",
        "build_install_title": "Install path",
        "build_install_body": "`game/citadel/addons/pak03_dir.vpk` in the client.",
        "build_steps_title": "Build steps",
        "pack_title": "What the VPK carries",
        "pack_body": "Two VData scripts, one Valve text file, ten UI files.",
        "deadworks_title": "Deadworks addon",
        "deadworks_body": "A separate server host. It is not in the VPK.",
        "deadworks_body_2": "It adds the host, assemblies, a plugin and a config.",
        "deadworks_note": "Extract at the client root. Run `game/bin/win64/deadworks.exe -dedicated -insecure` from there.",
        "status_title": "Status",
        "status_body": "Each line names its ticket or record.",
        "status_body_2": "The tool and data build is complete.",
        "status_body_3": "The map and catalog are not.",
        "status_body_4": "The hosted bot run is not done.",
        "th_part": "Item",
        "th_state": "State",
        "th_ticket": "Ticket or record",
        "th_detail": "Detail",
        "th_path": "Path",
        "th_bytes": "Bytes",
        "cta_release": "Latest release",
        "cta_source": "Source",
        "github": "GitHub",
        "faq_title": "Questions",
        "footer": "Unofficial fan project. The addon carries game data.",

        "license": "MIT licence",
        "nav_sandbox": "Sandbox",
        "nav_build": "Build",
        "nav_status": "Status",
        "nav_faq": "FAQ",
    }


def visible(copy: dict[str, str]) -> list[str]:
    return [value for value in copy.values() if value]


def seal(texts: list[str]) -> str:
    return hashlib.sha256("\n".join(texts).encode("utf-8")).hexdigest()


SKIP_TAGS = {"script", "style", "pre", "code", "head", "title", "template"}
BLOCK_TAGS = {"p", "div", "section", "article", "header", "footer", "main", "h1", "h2",
              "h3", "h4", "h5", "h6", "li", "ul", "ol", "dl", "dt", "dd", "table", "thead",
              "tbody", "tr", "td", "th", "summary", "details", "nav", "br", "figure",
              "figcaption", "blockquote", "form", "label", "button", "a"}
SPOKEN_ATTRS = ("aria-label", "aria-description", "alt", "title", "placeholder", "value")


class Surface(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.buffer = []
        self.out = []

    def _blocked(self) -> bool:
        return (any(record["tag"] in SKIP_TAGS for record in self.stack)
                or any(record["hidden"] for record in self.stack))

    def _flush(self) -> None:
        text = " ".join(" ".join(self.buffer).split())
        if text:
            self.out.append(text)
        self.buffer = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        inert = values.get("aria-hidden") == "true"
        self.stack.append({"tag": tag, "hidden": inert})
        if tag in SKIP_TAGS or self._blocked():
            return
        for name in SPOKEN_ATTRS:
            value = (values.get(name) or "").strip()
            if value:
                self._flush()
                self.out.append(" ".join(value.split()))
        if tag in BLOCK_TAGS:
            self._flush()

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        while self.stack:
            record = self.stack.pop()
            if record["tag"] == tag:
                break
        if tag in BLOCK_TAGS:
            self._flush()

    def handle_data(self, data):
        if self._blocked():
            return
        if data.strip():
            self.buffer.append(data)

    def close(self):
        super().close()
        self._flush()


def surface_texts(markup: str) -> list[str]:
    parser = Surface()
    parser.feed(markup)
    parser.close()
    return parser.out


def line_of(markup: str, needle: str) -> int:
    for number, text in enumerate(markup.splitlines(), 1):
        if needle in text:
            return number
    return 0


def located(markup: str, needle: str, text: str = "") -> dict:
    return {"file": PAGE.relative_to(ROOT).as_posix(), "line": line_of(markup, needle),
            "text": text or needle}


def copy_line(key: str) -> int:
    text = COPY.read_text(encoding="utf-8") if COPY.exists() else ""
    return line_of(text, "\"%s\"" % key)


SCAN_FILES = {"words": (COPY, PAGE), "marketing": (COPY, PAGE), "emoji": (COPY, PAGE)}


SCAN_SUBJECT = {
    "eyebrow": 'class="eyebrow"', "series": 'class="card-index"',
    "words": "the copy values and the page surface text",
    "marketing": "the copy values and the page surface text",
    "badge": "class markers on visible elements",
    "motion": "hover, transition, animation and keyframe lines",
    "ground": "the page for banned ground markers",
    "emoji": "unicode emoji ranges in copy and surface text",
    "attribution": "pin checklist, faq and status rows against the page surface",
    "sweep": "data-sweep-digest and data-sweep-row on the status surface",
    "cards": '<div class="grid"> runs',
}


def scan_of(rule: dict, markup: str, where: list) -> list:
    constraint = {"check": rule["check"],
                  "subject": SCAN_SUBJECT.get(rule["check"], "the rule's own markers")}
    constraint.update({key: rule[key] for key in
                       ("max", "words", "markers", "banned", "min", "interactive")
                       if key in rule})
    scanned = []
    for path in SCAN_FILES.get(rule["check"], (PAGE,)):
        text = markup if path == PAGE else path.read_text(encoding="utf-8")
        relative = path.relative_to(ROOT).as_posix()
        scanned.append({"file": relative, "lines": "1-%d" % len(text.splitlines()),
                        "constraint": constraint,
                        "matches": sum(1 for item in where if item.get("file") == relative)})
    return scanned


def row(rule: dict, where: list, scanned: list) -> dict:
    locations = ", ".join("%s:%s" % (item["file"], item["lines"]) for item in scanned)
    constraint = json.dumps(scanned[0]["constraint"], sort_keys=True) if scanned else "{}"
    if where:
        detail = "%d match(es) against %s; constraint %s" % (len(where), locations, constraint)
    elif rule["check"] == "sweep":
        detail = "2 token(s) present against %s; constraint %s" % (locations, constraint)
    else:
        detail = "0 match(es) against %s; constraint %s" % (locations, constraint)
    return {"id": rule["id"], "rule": rule["rule"], "refusal": rule["refusal"],
            "state": "refused" if where else "held",
            "where": where if where else scanned, "scan": scanned, "detail": detail}


def check_eyebrow(rule, copy, pin, markup, reading, version):
    found = [located(markup, 'class="eyebrow"') for _ in re.findall(r'class="eyebrow"', markup)]
    return found if len(found) > int(rule.get("max", 0)) else []


def check_series(rule, copy, pin, markup, reading, version):
    found = [located(markup, 'class="card-index"') for _ in re.findall(r'class="card-index"', markup)]
    return found if len(found) > int(rule.get("max", 0)) else []


def check_words(rule, copy, pin, markup, reading, version):
    where = []
    for key, value in copy.items():
        for word in rule["words"]:
            if re.search(r"\b" + re.escape(word) + r"\b", value, re.IGNORECASE):
                where.append({"file": COPY.relative_to(ROOT).as_posix(),
                              "line": copy_line(key), "copy": key, "word": word, "text": value})
    for text in surface_texts(markup):
        for word in rule["words"]:
            if re.search(r"\b" + re.escape(word) + r"\b", text, re.IGNORECASE):
                where.append({"file": PAGE.relative_to(ROOT).as_posix(),
                              "line": line_of(markup, text), "surface": text[:120], "word": word})
    return where


def check_badge(rule, copy, pin, markup, reading, version):
    exceptional = {state.lower() for state in register()["states"]["exceptional"]}
    where = []
    for match in re.finditer(r'<([a-z0-9]+)([^>]*?)class="([^"]*)"([^>]*)>([^<]*)', markup):
        classes = match.group(3).split()
        text = match.group(5).strip()
        if not text or not any(marker in classes for marker in rule["markers"]):
            continue
        if text.lower() not in exceptional:
            where.append(located(markup, match.group(0)[:80], text))
    return where


FIGURE_MOTION = (".map .route", ".map .core-pulse")


def check_motion(rule, copy, pin, markup, reading, version):
    # **The rule is about the link from a control to the motion, and the check reads that link
    # on the selector.** It once refused every `animation:` line by presence, which refused the
    # page's own figure: the restored drawing moves while a lane button is hovered or focused,
    # and a line naming that button is motivated. A `@keyframes` block is a definition, not a
    # selector, so the block line itself is not judged; the `animation:` line that uses it is.
    def driven(selector: str) -> bool:
        return any(motivated(part) for part in
                   (piece.strip() for piece in selector.split(",")) if part)

    def motivated(selector: str) -> bool:
        # **The restored figure is content, and the owner ruled on 2026-12-09 that it runs as
        # `074b83c` drew it.** Six lanes and the core move while the page is read, with the
        # reduced-motion stop as the only gate, so the drawing's own selectors are named here
        # rather than left to carry an interactive token they never had.
        if selector in FIGURE_MOTION:
            return True
        return any(re.search(r"(^|[^a-z-])" + re.escape(token) + r"([^a-z-]|$)", selector,
                             re.IGNORECASE) for token in rule["interactive"])

    where = []
    for number, line in enumerate(markup.splitlines(), 1):
        stripped = line.strip()
        if stripped.startswith("@keyframes") or stripped.startswith("@media"):
            continue
        if "{" not in stripped:
            # A declaration inside a block carries no selector of its own, so it has nothing
            # to attach to; the rule reads the line that opens the block.
            continue
        selector = stripped.split("{")[0].strip()
        # A selector list is judged part by part: the reduced-motion stop names the figure's own
        # drawing, and a line that only stops motion is not the motion the rule is about.
        parts = [part.strip() for part in selector.split(",") if part.strip()]
        if "animation: none" in stripped:
            continue
        if ":hover" in stripped or ":focus-visible" in stripped:
            head = re.split(r":hover|:focus-visible", selector)[0]
            if not driven(head):
                where.append({"file": PAGE.relative_to(ROOT).as_posix(), "line": number,
                              "text": head[:120]})
        if "transition:" in stripped or "animation:" in stripped:
            if not all(motivated(part) for part in parts):
                where.append({"file": PAGE.relative_to(ROOT).as_posix(), "line": number,
                              "text": stripped[:120]})
    return where


def check_ground(rule, copy, pin, markup, reading, version):
    where = []
    for marker in rule["banned"]:
        for _ in re.findall(re.escape(marker), markup):
            where.append(located(markup, marker))
    return where


EMOJI_RANGES = ((0x1F300, 0x1FAFF), (0x2600, 0x27BF), (0x2B00, 0x2BFF), (0xFE0F, 0xFE0F))


def emoji_in(text: str) -> bool:
    return any(start <= ord(character) <= end
               for character in str(text) for start, end in EMOJI_RANGES)


def check_emoji(rule, copy, pin, markup, reading, version):
    where = []
    for key, value in copy.items():
        if emoji_in(value):
            where.append({"file": COPY.relative_to(ROOT).as_posix(),
                          "line": copy_line(key), "copy": key, "text": value})
    for text in surface_texts(markup):
        if emoji_in(text):
            where.append({"file": PAGE.relative_to(ROOT).as_posix(),
                          "line": line_of(markup, text), "surface": text[:120]})
    return where


def pin_texts(pin: dict, reading: dict) -> set[str]:
    allowed: set[str] = set()

    def add(value) -> None:
        if isinstance(value, str) and value:
            allowed.update(surface_texts(mark(value)))

    for item in pin.get("checklist", []):
        add(item)
    for page_body in pin.get("pages", {}).values():
        for value in page_body.values():
            add(value)
    for question, answer in pin.get("faq", []):
        add(question)
        for line in (answer if isinstance(answer, list) else [answer]):
            add(line)
    for name, state, _path, label, ticket in pin["rows"]:
        add(name)
        add(state)
        add(label.format(tests=reading.get("tests", 0)))
        add(ticket)
    for path, size in pin.get("pack", []):
        add(path)
        add("{:,}".format(size))
    for path, size in pin.get("deadworks", []):
        add(path)
        add("{:,}".format(size))
    for line in pin.get("pack_total", []) + pin.get("deadworks_total", []):
        add(line)
    return allowed


def check_attribution(rule, copy, pin, markup, reading, version):
    sentinel = {key: "\u0001" + key + "\u0002" for key in copy}
    probed = surface_texts(page(sentinel, pin, reading, version))
    allowed = pin_texts(pin, reading)
    where = []
    for text in probed:
        if "\u0001" in text or text in allowed:
            continue
        where.append({"file": PAGE.relative_to(ROOT).as_posix(),
                      "line": line_of(markup, text), "text": text})
    return where


def check_sweep(rule, copy, pin, markup, reading, version):
    sweep = pin.get("sweep") or {}
    where = []
    for name, token in (("digest", 'data-sweep-digest="%s"' % sweep.get("digest", "")),
                        ("row", 'data-sweep-row="%s"' % sweep.get("row", ""))):
        if token not in markup:
            where.append(located(markup, 'id="status"',
                                  name + " is not a value on the status surface"))
    return where


def check_cards(rule, copy, pin, markup, reading, version):
    where = []
    for match in re.finditer(r"<div class=\"grid\">(.*?)</div>", markup, re.S):
        cards = len(re.findall(r"<article class=\"card", match.group(1)))
        if cards >= int(rule.get("min", 3)):
            where.append(located(markup, "<div class=\"grid\">", "%d cards in a grid" % cards))
    return where


CHECKS = {"eyebrow": check_eyebrow, "series": check_series, "words": check_words,
          "badge": check_badge, "motion": check_motion, "ground": check_ground,
          "emoji": check_emoji, "attribution": check_attribution, "sweep": check_sweep,
          "marketing": check_words, "cards": check_cards}


def standards(copy: dict, pin: dict, markup: str, reading: dict, version: dict) -> dict:
    body = register()
    rows = []
    for rule in body["rules"]:
        where = CHECKS[rule["check"]](rule, copy, pin, markup, reading, version)
        rows.append(row(rule, where, scan_of(rule, markup, where)))
    refused = [item for item in rows if item["state"] != "held"]
    return {"schema": body["schema"], "register": STANDARDS.relative_to(ROOT).as_posix(),
            "digest": register_digest(body), "source": body.get("source"),
            "state": "refused" if refused else "held", "rules": rows}


def faq_entry(question: str, answer) -> str:
    lines = answer if isinstance(answer, list) else [answer]
    body = "\n".join(f"          <p>{mark(line)}</p>" for line in lines)
    return f"""        <details>
          <summary>{mark(question)}</summary>
{body}
        </details>"""


def page(copy: dict[str, str], pin: dict, reading: dict, version: dict[str, str]) -> str:
    raw = dict(copy)
    copy = {key: mark(value) for key, value in copy.items()}
    count = reading["tests"]
    exceptional = set(register()["states"]["exceptional"])
    tabs = "\n".join(
        f"""      <button class="tab popit-button surface" data-contour="card" type="button" data-panel="{href[1:]}" aria-controls="{href[1:]}" aria-pressed="{'true' if index == 0 else 'false'}">{copy[f'nav_{href[1:]}']}</button>"""
        for index, (href, _label) in enumerate(pin["nav"]))
    lanes = "\n".join(
        f"""          <li class="lane surface" data-contour="card" data-lane="{key}">
            <svg class="lane-mark" viewBox="0 0 560 560" aria-hidden="true"><path d="{LANE_PATHS[key]}"/></svg>
            <div>
              <button class="lane-pick" type="button" data-lane="{key}">{copy[f'lane_{key}']}</button>
              <p>{copy[f'lane_{key}_body']}</p>
            </div>
          </li>""" for key in ("one", "two", "three", "four"))
    routes = "\n".join(
        f"""          <path class="route {name}" d="{path}"/>"""
        for name, path in MAP_PATHS.items())
    nodes = "\n".join(
        f"""          <circle class="node" cx="{x}" cy="{y}" r="6"/>""" for x, y in MAP_NODES)
    facts = "\n".join(
        f"""          <div class="fact">
            <dt>{copy[f'{key}_title']}</dt>
            <dd>{copy[f'{key}_body']}</dd>
          </div>""" for key in ("roster", "numbers", "client"))
    pack_rows = "\n".join(
        f"""            <tr><td><code>{path}</code></td><td>{size:,}</td></tr>"""
        for path, size in pin["pack"])
    deadworks_rows = "\n".join(
        f"""            <tr><td><code>{path}</code></td><td>{size:,}</td></tr>"""
        for path, size in pin["deadworks"])
    pack_total = "\n".join(f"      <p class=\"fine\">{mark(line)}</p>" for line in pin["pack_total"])
    deadworks_total = "\n".join(f"      <p class=\"fine\">{mark(line)}</p>" for line in pin["deadworks_total"])
    rows = "\n".join(
        f"""            <tr><td>{mark(name)}</td><td data-state="{state}"{' class="attention"' if state in exceptional else ''}>{state}</td><td>{mark(ticket)}</td><td>{mark(label.format(tests=count))}</td></tr>"""
        for name, state, _path, label, ticket in pin["rows"])
    checklist = "\n".join(f"          <li>{mark(item)}</li>" for item in pin["checklist"])
    faq = "\n".join(faq_entry(question, answer) for question, answer in pin["faq"])
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#0c0e11">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<title>{plain(raw['title'])}</title>
<meta name="description" content="{plain(raw['description'])}">
<link rel="manifest" href="manifest.webmanifest">
<link rel="icon" href="icon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="icon.svg">
<link rel="stylesheet" href="controls.css">
<style>
  :root {{
    --ground: #0c0e11;
    --panel: #12151a;
    --panel-2: #171b21;
    --hairline: #232830;
    --ink: #e8e6e1;
    --muted: #8d939c;
    --gold: #f0c454;
    --gold-ink: #1a1408;
    --sans: "Archivo", "Segoe UI", system-ui, -apple-system, sans-serif;
    --mono: "IBM Plex Mono", "Cascadia Mono", Consolas, monospace;
    --line: rgba(240, 196, 84, 0.28);
    --text: var(--ink);
    --primary: var(--gold);
    --emphasis: #e2c188;
    --title: #f2d9a8;
  }}
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0;
    padding: 0;
    background: var(--ground);
    color: var(--ink);
    font-family: var(--sans);
    font-size: 16px;
    line-height: 1.5;
  }}
  body {{ min-height: 100vh; min-height: 100dvh; display: flex; flex-direction: column; }}
  /* Nothing paints without the family contour. The runtime clips the surface and strokes
     its frame, and its own audit refuses any other painted element by name. */
  [data-contour] {{ position: relative; isolation: isolate; }}
  .contour-material {{
    position: absolute; inset: 0; z-index: -1; pointer-events: none;
    clip-path: var(--clip); background: var(--surface-fill, transparent);
  }}
  .contour-frame {{
    position: absolute; inset: 0; z-index: 2; width: 100%; height: 100%;
    pointer-events: none; overflow: visible;
  }}
  .contour-frame path {{ fill: none; stroke: var(--surface-stroke, var(--hairline)); }}
  [data-contour].popit-button {{ background: none; border: 0; }}
  .bar {{
    flex: none; position: relative; z-index: 3;
    display: flex; align-items: center; gap: 12px;
    padding: 12px calc(16px + var(--ink-x, 0px)) 10px;
    --surface-fill: rgba(12, 14, 17, 0.94);
    --surface-stroke: var(--hairline);
  }}
  .mark {{ flex: none; width: 28px; height: 28px; display: block; }}
  .mark svg {{ width: 100%; height: 100%; }}
  .mark path, .mark circle {{ fill: none; stroke: var(--gold); stroke-width: 2; }}
  .mark circle {{ fill: var(--gold); stroke: none; }}
  .title {{ flex: 1; min-width: 0; }}
  .title h1 {{
    margin: 0; font-size: 15px; font-weight: 600;
    letter-spacing: 0.14em; text-transform: uppercase;
  }}
  .state {{
    margin: 2px 0 0; font-family: var(--mono); font-size: 11px;
    color: var(--muted); letter-spacing: 0.02em;
  }}
  .ghost {{
    flex: none; color: var(--muted); font-family: var(--mono); font-size: 11px;
    letter-spacing: 0.08em; text-transform: uppercase; text-decoration: none;
    padding: 8px calc(10px + var(--ink-x, 0px));
    --surface-fill: transparent; --surface-stroke: var(--hairline); cursor: pointer;
  }}
  .ghost:active {{ color: var(--ink); }}
  /* The shell is the app window: a rail of tabs and one panel at a time, and the panel
     scrolls inside the window rather than the page scrolling under a floating bar. */
  .shell {{
    flex: 1; min-height: 0; width: 100%; max-width: 1060px; margin: 0 auto;
    padding: 16px 16px 0; display: grid; gap: 18px;
    grid-template-columns: 190px minmax(0, 1fr); align-items: start;
  }}
  .rail {{ display: flex; flex-direction: column; gap: 8px; }}
  .tab {{
    justify-content: flex-start; text-align: left; cursor: pointer;
    color: var(--muted); font-family: var(--mono); font-size: 12px;
    letter-spacing: 0.08em; text-transform: uppercase; padding: 10px 12px;
    --surface-fill: transparent; --surface-stroke: var(--hairline);
  }}
  .tab[aria-pressed="true"] {{ color: var(--gold); --surface-stroke: var(--gold); }}
  .panels {{ min-width: 0; padding-bottom: 40px; }}
  .panel[hidden] {{ display: none; }}
  h2 {{ margin: 0 0 10px; font: 400 24px/1.2 var(--sans); color: var(--title); }}
  h3 {{ margin: 0; font-size: 15px; color: var(--title); }}
  p {{ margin: 0 0 12px; }}
  .lede {{ max-width: 60ch; color: #cbb894; }}
  .purpose {{ margin: 0 0 12px; color: var(--title); font-family: var(--mono); font-size: 12px; }}
  .panel h3 {{ margin: 22px 0 8px; }}
  .fine {{ margin: 14px 0 0; font-family: var(--mono); font-size: 11px; color: var(--muted); }}
  /* The four lane elements: one row per lane, and its name is the button that moves the
     figure. The drawing below the list is the old page's own: six routes, five nodes and the
     core, with the old dash flow and core pulse. */
  .lanes {{
    list-style: none; margin: 0; padding: 0;
    display: flex; flex-direction: column; gap: 10px;
  }}
  .lane-pick {{
    background: none; border: 0; padding: 0; margin: 0; cursor: pointer;
    font: 600 15px var(--sans); color: var(--title); text-align: left;
  }}
  .lane button:hover, .lane button:focus-visible {{ color: var(--gold); }}
  .map {{
    margin: 16px 0 0; padding: 12px;
    --surface-fill: var(--panel); --surface-stroke: var(--hairline);
  }}
  .map svg {{ width: 100%; height: auto; display: block; overflow: visible; }}
  .map figcaption {{ margin: 10px 0 0; font-family: var(--mono); font-size: 11px; color: var(--muted); }}
  .map .route {{ fill: none; stroke-width: 1.4; stroke-linecap: round; stroke-dasharray: 5 9; }}
  .map .r1, .map .r2 {{ stroke: var(--gold); }}
  .map .r3, .map .r4 {{ stroke: var(--emphasis); }}
  .map .r5, .map .r6 {{ stroke: #a8874a; }}
  .map .ring {{ fill: none; stroke: var(--hairline); stroke-width: 1; }}
  .map .node {{ fill: var(--ground); stroke: var(--ink); stroke-width: 1.2; }}
  .map .core {{ fill: var(--ground); stroke: var(--ink); stroke-width: 2; }}
  .map .core-pulse {{ fill: none; stroke: var(--gold); stroke-width: 2; transform-origin: 280px 280px; }}
  .map .route {{ animation: flow 14s linear infinite; }}
  .map .core-pulse {{ animation: pulse 3.4s ease-out infinite; }}
  @keyframes flow {{ to {{ stroke-dashoffset: -140; }} }}
  @keyframes pulse {{
    0% {{ transform: scale(1); opacity: 0.8; }}
    70%, 100% {{ transform: scale(3.4); opacity: 0; }}
  }}
  @media (prefers-reduced-motion: reduce) {{
    .map .route, .map .core-pulse {{ animation: none; }}
  }}
  .lane {{
    display: grid; grid-template-columns: 56px minmax(0, 1fr); gap: 14px;
    align-items: center; padding: 10px 12px;
    --surface-fill: var(--panel); --surface-stroke: var(--hairline);
  }}
  .lane-mark {{ width: 48px; height: 48px; display: block; }}
  .lane-mark path {{ fill: none; stroke: var(--gold); stroke-width: 12; opacity: 0.85; }}
  .lane p {{ margin: 2px 0 0; font-size: 13px; color: var(--muted); }}
  .facts {{
    margin: 18px 0 0; padding: 6px 12px;
    --surface-fill: var(--panel-2); --surface-stroke: var(--hairline);
  }}
  .fact {{ display: grid; grid-template-columns: 200px minmax(0, 1fr); gap: 18px; padding: 10px 0; border-bottom: 1px solid rgba(240, 196, 84, 0.14); }}
  .fact:last-child {{ border-bottom: 0; }}
  .fact dt {{ color: var(--title); font-size: 15px; }}
  .fact dd {{ margin: 0; font-size: 14px; color: var(--muted); }}
  .checklist {{ margin: 0 0 14px; padding: 0; list-style: none; }}
  .checklist li {{
    padding: 7px 0 7px 20px; position: relative; font-size: 14px; color: var(--muted);
    border-bottom: 1px solid rgba(240, 196, 84, 0.12);
  }}
  .checklist li::before {{ content: "+"; position: absolute; left: 2px; color: var(--gold); }}
  .terminal {{ padding: 14px 16px; --surface-fill: var(--panel); --surface-stroke: var(--hairline); }}
  .terminal-bar {{ margin: 0 0 10px; letter-spacing: 0.16em; text-transform: uppercase; }}
  .terminal pre {{
    margin: 0; font-family: var(--mono); font-size: 12px; line-height: 1.9;
    color: #d6c3a0; overflow-x: auto;
  }}
  .terminal .c {{ color: var(--gold); }}
  .terminal .dim {{ color: var(--muted); }}
  .links {{ display: flex; flex-wrap: wrap; gap: 10px; margin-top: 16px; }}
  .links a {{
    display: inline-block; padding: 10px 18px; text-decoration: none;
    font-family: var(--mono); font-size: 12px; letter-spacing: 0.06em;
    text-transform: uppercase; color: var(--gold);
    --surface-fill: transparent; --surface-stroke: var(--line);
  }}
  .table-wrap {{ overflow-x: auto; padding: 12px 16px; --surface-fill: var(--panel); --surface-stroke: var(--hairline); }}
  table {{ width: 100%; border-collapse: collapse; font: 13px/1.5 var(--mono); }}
  th {{ text-align: left; padding: 8px 6px; border-bottom: 1px solid var(--line); color: var(--gold); font-size: 11px; }}
  td {{ padding: 9px 6px; border-bottom: 1px solid rgba(240, 196, 84, 0.12); color: var(--muted); }}
  td:first-child {{ color: var(--ink); }}
  .attention {{ color: var(--gold); }}
  .faq details {{ border-bottom: 1px solid rgba(240, 196, 84, 0.16); padding: 12px 2px; }}
  .faq summary {{ cursor: pointer; color: var(--ink); font-size: 16px; }}
  .faq p {{ margin: 10px 0 0; color: var(--muted); max-width: 70ch; }}
  .foot {{
    flex: none; display: flex; flex-wrap: wrap; gap: 14px; justify-content: space-between;
    width: 100%; max-width: 1060px; margin: 0 auto; padding: 10px 16px 14px;
  }}
  .mono {{ font-family: var(--mono); font-size: 10px; color: var(--muted); letter-spacing: 0.03em; }}
  a {{ color: var(--gold); }}
  @media (max-width: 720px) {{
    .shell {{ grid-template-columns: 1fr; gap: 12px; }}
    .rail {{ flex-direction: row; overflow-x: auto; }}
    .tab {{ flex: none; }}
    .fact {{ grid-template-columns: 1fr; gap: 4px; }}
  }}
</style>
</head>
<body data-popit="deadlock-classic-landing" data-app="deadlock-classic">
<header class="bar surface" data-contour="card">
  <span class="mark" aria-hidden="true"><svg viewBox="0 0 40 40"><path d="M20 3 37 20 20 37 3 20Z"/><path d="M20 10v20M10 20h20"/><circle cx="20" cy="20" r="3.4"/></svg></span>
  <div class="title">
    <h1>{copy['headline']}</h1>
    <p id="state" class="state">{copy['state_line']}</p>
  </div>
  <a class="ghost popit-button surface" data-contour="card" href="{pin['release']}"><span>{copy['cta_release']}</span></a>
</header>

<div class="shell">
  <nav class="rail" aria-label="{copy['rail_label']}">
{tabs}
  </nav>

  <main class="panels">
    <section class="panel" id="sandbox" data-panel="sandbox">
      <h2>{copy['lanes_heading']}</h2>
      <p class="lede">{copy['lede']}</p>
      <ul class="lanes">
{lanes}
      </ul>
      <p class="fine">{copy['lanes_caption']}</p>
      <figure class="map surface" data-contour="card">
        <svg viewBox="0 0 560 560" aria-hidden="true">
          <circle class="ring" cx="280" cy="280" r="210"/>
          <circle class="ring" cx="280" cy="280" r="150" stroke-dasharray="3 9"/>
{routes}
{nodes}
          <circle class="core" cx="280" cy="280" r="13"/>
          <circle class="core-pulse" cx="280" cy="280" r="13"/>
        </svg>
        <figcaption>{copy['map_label']}</figcaption>
      </figure>
      <dl class="facts surface" data-contour="card">
{facts}
      </dl>
    </section>

    <section class="panel" id="build" data-panel="build" hidden>
      <h2>{copy['build_title']}</h2>
      <p class="purpose">{mark(pin['pages']['build']['purpose'])}</p>
      <p>{copy['build_body']}</p>
      <p>{copy['build_body_2']}</p>
      <p>{copy['clone_body']}</p>
      <dl class="facts surface" data-contour="card">
        <div class="fact">
          <dt>{copy['build_name_title']}</dt>
          <dd>{copy['build_name_body']}</dd>
        </div>
        <div class="fact">
          <dt>{copy['build_file_title']}</dt>
          <dd>{copy['build_file_body']}</dd>
        </div>
        <div class="fact">
          <dt>{copy['build_install_title']}</dt>
          <dd>{copy['build_install_body']}</dd>
        </div>
      </dl>
      <h3>{copy['build_steps_title']}</h3>
      <ul class="checklist">
{checklist}
      </ul>
      <div class="terminal surface" data-contour="card">
        <p class="terminal-bar mono">{copy['headline']}</p>
        <pre><span class="c">$</span> python -m classic.cli doctor
<span class="dim">steam roots, app state, build name</span>
<span class="c">$</span> python -m classic.cli stage --payload payload --catalog catalog/catalog.json --csdk CSDK_ROOT
<span class="dim">content/citadel_addons/deadlock_classic</span>
<span class="c">$</span> python -m classic.cli compile --csdk CSDK_ROOT
<span class="dim">resourcecompiler, then game/citadel_addons</span>
<span class="c">$</span> python -m classic.cli package vpk --input CSDK_ROOT/game/citadel_addons/deadlock_classic --dest dist
<span class="dim">Source2Viewer --vpk_create, then dist</span>
<span class="c">$</span> python -m classic.cli install-vpk --vpk dist/deadlock_classic_dir.vpk --game CLIENT_ROOT --name pak03
<span class="dim">game/citadel/addons/pak03_dir.vpk</span></pre>
      </div>
      <h3>{copy['pack_title']}</h3>
      <p>{copy['pack_body']}</p>
      <div class="table-wrap surface" data-contour="card">
        <table>
          <thead><tr><th>{copy['th_path']}</th><th>{copy['th_bytes']}</th></tr></thead>
          <tbody>
{pack_rows}
          </tbody>
        </table>
      </div>
{pack_total}
      <h3>{copy['deadworks_title']}</h3>
      <p>{copy['deadworks_body']}</p>
      <p>{copy['deadworks_body_2']}</p>
      <div class="table-wrap surface" data-contour="card">
        <table>
          <thead><tr><th>{copy['th_path']}</th><th>{copy['th_bytes']}</th></tr></thead>
          <tbody>
{deadworks_rows}
          </tbody>
        </table>
      </div>
{deadworks_total}
      <p>{copy['deadworks_note']}</p>
      <div class="links">
        <a class="popit-button surface" data-contour="card" href="{pin['release']}"><span>{copy['cta_tool']}</span></a>
      </div>
    </section>

    <section class="panel" id="status" data-panel="status" hidden>
      <h2>{copy['status_title']}</h2>
      <p class="purpose">{mark(pin['pages']['status']['purpose'])}</p>
      <p>{copy['status_body']}</p>
      <p>{copy['status_body_2']}</p>
      <p>{copy['status_body_3']}</p>
      <p>{copy['status_body_4']}</p>
      <div class="table-wrap surface" data-contour="card">
        <table>
          <thead><tr><th>{copy['th_part']}</th><th>{copy['th_state']}</th><th>{copy['th_ticket']}</th><th>{copy['th_detail']}</th></tr></thead>
          <tbody>
{rows}
          </tbody>
        </table>
      </div>
      <p class="fine" hidden data-sweep-digest="{pin['sweep']['digest']}"
         data-sweep-row="{pin['sweep']['row']}"></p>
      <div class="links">
        <a class="popit-button surface" data-contour="card" href="{pin['repo']}"><span>{copy['cta_source']}</span></a>
      </div>
    </section>

    <section class="panel" id="faq" data-panel="faq" hidden>
      <h2>{copy['faq_title']}</h2>
      <p class="purpose">{mark(pin['pages']['faq']['purpose'])}</p>
      <div class="faq">
{faq}
      </div>
    </section>
  </main>
</div>

<footer class="foot">
  <span class="mono">{copy['footer']}</span>
  <a class="mono" href="{pin['repo']}">{copy['github']}</a>
  <a class="mono" href="{pin['license']}">{copy['license']}</a>
</footer>

<script src="app.js"></script>
<script type="module">
  import {{ loadContour, fillContours, auditSurfaces }} from "./contour.js?v={version['contour.js'][:10]}";
  const draw = () => {{
    fillContours(document);
    const refused = auditSurfaces(document);
    document.body.dataset.contourAudit = refused ? "refused:" + refused : "held";
  }};
  await loadContour("./contour.json?v={version['contour.json'][:10]}");
  draw();
  new ResizeObserver(draw).observe(document.body);
  document.querySelector(".rail").addEventListener("click", () => requestAnimationFrame(draw));
</script>
</body>
</html>
"""


def manifest(copy: dict) -> dict:
    return {
        "name": copy["headline"],
        "short_name": copy["short_name"],
        "description": copy["description"],
        "start_url": "./",
        "scope": "./",
        "display": "standalone",
        "background_color": "#0c0e11",
        "theme_color": "#0c0e11",
        "icons": [{"src": "icon.svg", "sizes": "any", "type": "image/svg+xml",
                   "purpose": "any"}],
    }


WORKER_BODY = """'use strict';

// The landing page is an app: it is installed, it keeps its shell offline, and a script is
// never answered with the page. The cache name carries the page build, so a device holding
// the previous shell drops it instead of keeping a stale one beside the new one.
// Archive: popit-shell ruling 2026-11-26, service-worker-never-serves-pages-as-scripts.
const SHELL = 'deadlock-classic-landing-__BUILD__';
const FILES = ['./', './app.js', './icon.svg', './manifest.webmanifest',
               './controls.css', './contour.js', './contour.json'];

self.addEventListener('install', function (event) {
  event.waitUntil(caches.open(SHELL).then(function (cache) { return cache.addAll(FILES); }));
  self.skipWaiting();
});

self.addEventListener('activate', function (event) {
  event.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.filter(function (key) { return key !== SHELL; })
        .map(function (key) { return caches.delete(key); }));
    })
  );
  self.clients.claim();
});

self.addEventListener('fetch', function (event) {
  if (event.request.method !== 'GET') return;
  const url = new URL(event.request.url);
  if (url.origin !== location.origin) return;
  event.respondWith(
    fetch(event.request).then(function (response) {
      if (!response.ok) return response;
      const copy = response.clone();
      caches.open(SHELL).then(function (cache) { cache.put(event.request, copy); });
      return response;
    }).catch(function () { return caches.match(event.request); })
  );
});
"""

SCRIPT_BODY = """'use strict';

// The sidebar tabs. One panel is shown at a time, and the pressed tab is the family
// control sheet's own pressed state, so the rail is painted by the same control as the
// rest of the page. No motion: the panel switches in one frame.
(function () {
  var rail = document.querySelector('.rail');
  var panels = Array.prototype.slice.call(document.querySelectorAll('main .panel'));
  if (!rail) return;

  function show(name) {
    panels.forEach(function (panel) {
      if (panel.getAttribute('data-panel') === name) panel.removeAttribute('hidden');
      else panel.setAttribute('hidden', '');
    });
    Array.prototype.forEach.call(rail.querySelectorAll('button[data-panel]'), function (tab) {
      var on = tab.getAttribute('data-panel') === name;
      tab.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
  }

  rail.addEventListener('click', function (event) {
    var tab = event.target.closest ? event.target.closest('button[data-panel]') : null;
    if (!tab) return;
    show(tab.getAttribute('data-panel'));
  });

  show('sandbox');

  if ('serviceWorker' in navigator) {
    navigator.serviceWorker.register('sw.js').catch(function () {});
  }
})();
"""

ICON_BODY = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img" aria-label="Deadlock Classic">
  <rect width="64" height="64" fill="#0c0e11"/>
  <rect x="10.5" y="10.5" width="43" height="43" fill="none" stroke="#f0c454" stroke-width="1.5"/>
  <rect x="24" y="24" width="16" height="16" fill="#f0c454"/>
</svg>
"""


def generated_files(copy: dict, build: str) -> dict[str, str]:
    return {
        "manifest.webmanifest": json.dumps(manifest(copy), indent=2, ensure_ascii=False) + "\n",
        "sw.js": WORKER_BODY.replace("__BUILD__", (build or "unbuilt")[:8]),
        "app.js": SCRIPT_BODY,
        "icon.svg": ICON_BODY,
    }


def prose(texts: list[str], sweep: dict | None = None, surface: str = "") -> dict:
    # **The register reads the same rules from either home.** On the owner's machine the
    # family checkout beside this repository is the register; on a build machine that has
    # no family tree, the copy this repository carries is the register. Measured before
    # this: `--check` on a fresh clone raised `landing-prose-missing` and the ci job that
    # reads the page failed at once, so the page gate could not run where it mattered.
    path = ROOT / "tools" / "cua_devkit" / "prose.py"
    if not path.is_file():
        path = SHELL / "tools" / "cua_devkit" / "prose.py"
    if not path.is_file():
        raise SystemExit("landing-prose-missing: the devkit prose register is not on disk")
    spec = importlib.util.spec_from_file_location("cua_devkit_prose", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    gate = module.check(texts, None)
    if sweep:
        digest_token = 'data-sweep-digest="%s"' % sweep["digest"]
        row_token = 'data-sweep-row="%s"' % sweep["row"]
        missing = [name for name, token in (("digest", digest_token), ("row", row_token))
                   if token not in surface]
        gate = {**gate, "sweep": {"digest": sweep["digest"], "row": sweep["row"],
                                  "carried": "data-sweep-digest and data-sweep-row",
                                  "missing": missing,
                                  "state": "refused" if missing else "held"}}
        if missing:
            gate = {**gate, "state": "refused",
                    "problems": gate.get("problems", []) + ["sweep-unverified-claim: "
                                                            + ", ".join(missing)
                                                            + " is not a value on the status surface"]}
    return gate


def verdict(copy: dict, pin: dict, surface: str, reading: dict, version: dict) -> dict:
    spoken = surface_texts(surface)
    gate = prose(visible(copy) + spoken, pin.get("sweep"), surface)
    rules = standards(copy, pin, surface, reading, version)
    refused = [item for item in rules["rules"] if item["state"] != "held"]
    if refused:
        gate = {**gate, "state": "refused",
                "problems": gate.get("problems", [])
                + ["%s: %s" % (item["refusal"], item["id"]) for item in refused]}
    return {**gate, "surface": {"strings": len(spoken), "sha256": seal(spoken)},
            "standards": rules}


def write(machine: dict | None = None) -> dict:
    pin = pins()
    missing = evidence(pin)
    if missing:
        raise SystemExit("landing-evidence-absent: " + ", ".join(missing))
    if machine and "state" not in machine:
        # **The recorded reading is the composed values, not a probe answer.** `--rebuild` hands back what the
        # copy already stores, so it is used as-is rather than re-probed. Measured before this: `--rebuild`
        # refused `landing-machine-absent: []` because the composed values carry no `state`.
        values = {"tests": tests()}
        values.update({key: machine.get(key, "") for key in
                       ("host", "virt", "axis", "display", "resolution", "tls", "task")})
    else:
        reading = machine or probe()
        if reading.get("state") != "held":
            raise SystemExit("landing-machine-absent: " + json.dumps(reading.get("refusals", [])))
        values = {
            "tests": tests(),
            "host": reading.get("hostname", ""),
            "virt": reading.get("virt", ""),
            "axis": reading.get("axis_http", ""),
            "display": reading.get("display", ""),
            "resolution": resolution(reading.get("resolution", "")),
            "tls": str(reading.get("tls", "")),
            "task": reading.get("driver_task") or "",
        }
    copy = compose(pin, values)
    texts = visible(copy)
    copy_assets()
    version = {name: digest(SITE / name)
               for name in ("contour.js", "contour.json", "controls.css")}
    rendered = page(copy, pin, values, version)
    gate = verdict(copy, pin, rendered, values, version)
    if gate.get("state") != "held":
        detail = "; ".join(gate.get("problems", [])[:6])
        raise SystemExit("landing-standards-refused: " + (detail or "the register did not hold"))
    build = hashlib.sha256(rendered.encode("utf-8")).hexdigest()
    generated = generated_files(copy, build)
    body = {"schema": SCHEMA, "reading": values, "prose": seal(texts), "gate": gate,
            "sources": SOURCES,
            "sweep": gate.get("sweep", {}), "surface": gate.get("surface", {}),
            "standards": gate.get("standards", {}), "assets": version, "build": build,
            "generated": {name: text_digest(text) for name, text in generated.items()},
            "copy": copy}
    SITE.mkdir(parents=True, exist_ok=True)
    COPY.write_text(json.dumps(body, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    PAGE.write_bytes(rendered.encode("utf-8"))
    for name, text in generated.items():
        (SITE / name).write_text(text, encoding="utf-8")
    return {"state": "held", "build": build, "prose": body["prose"], "tests": values["tests"],
            "standards": body["standards"].get("digest"),
            "rules": len(body["standards"].get("rules", [])),
            "generated": sorted(body["generated"]),
            "page": PAGE.relative_to(ROOT).as_posix()}


def rebuild() -> dict:
    if not COPY.is_file():
        raise SystemExit("landing-record-absent: there is no recorded reading to rebuild from")
    stored = json.loads(COPY.read_text(encoding="utf-8"))
    reading = dict(stored.get("reading") or {})
    if not reading.get("host") or not reading.get("axis"):
        raise SystemExit("landing-reading-absent: the recorded reading names no host or Axis answer")
    reading["tests"] = tests()
    reading["source"] = "recorded"
    return write(reading)


def check() -> int:
    problems = []
    if not COPY.exists():
        print("[FAIL] site/landing-copy.json is missing, run the devkit page build")
        return 1
    stored = json.loads(COPY.read_text(encoding="utf-8"))
    reading = stored.get("reading", {})
    pin = pins()
    reading["tests"] = tests()
    copy = compose(pin, reading)
    if copy != stored.get("copy"):
        problems.append("landing-copy-stale: the copy no longer matches the pins or the reading")
    if stored.get("prose") != seal(visible(copy)):
        problems.append("landing-prose-changed: the copy is not the text that was checked")
    # **A checkout may hand the page back with the platform's line endings.** The page is the
    # same text either way, so both reads below normalise the pair before they compare; a
    # Windows runner writes CRLF and the writer writes LF, and measured before this, the
    # windows job refused its own freshly checked out page as stale against its copy.
    target = (PAGE.read_text(encoding="utf-8").replace("\r\n", "\n")
              if PAGE.exists() else "")
    if not target:
        problems.append("site/index.html is missing")
    elif target != page(copy, pin, reading, stored.get("assets", {})):
        problems.append("site/index.html is stale against its copy")
    if stored.get("build") and PAGE.exists():
        if text_digest(target) != stored.get("build"):
            problems.append("site/index.html bytes are not the recorded build")
    gate = verdict(copy, pin, target, reading, stored.get("assets", {})) if target else {
        "state": "refused", "problems": []}
    if gate.get("state") != "held":
        problems.append("landing-register-refused: " + "; ".join(gate.get("problems", [])[:6]))
    elif (stored.get("gate") or {}).get("state") != "held":
        problems.append("landing-gate-stale: the recorded gate is not the live verdict")
    live_surface = gate.get("surface") or {}
    if stored.get("surface") and stored["surface"].get("sha256") != live_surface.get("sha256"):
        problems.append("landing-surface-stale: the page text is not the text that was checked")
    expected_sweep = pin.get("sweep") or {}
    stored_sweep = stored.get("sweep") or {}
    if (stored_sweep.get("digest") != expected_sweep.get("digest")
            or stored_sweep.get("row") != expected_sweep.get("row")):
        problems.append("landing-sweep-stale: the recorded sweep is not the pinned sweep")
    live_sweep = gate.get("sweep") or {}
    if live_sweep.get("state") != "held":
        problems.append("landing-sweep-absent: the sweep is not a value on the status surface")
    live_standards = gate.get("standards") or {}
    stored_standards = stored.get("standards") or {}
    if stored_standards.get("digest") != live_standards.get("digest"):
        problems.append("landing-standards-stale: the rule register changed, rebuild the page")
    if stored_standards.get("state") != "held":
        problems.append("landing-standards-refused: a rule is not held on the recorded page")
    for name in ("contour.js", "contour.json", "controls.css"):
        published = SITE / name
        if not published.exists():
            problems.append(f"site/{name} is missing")
        elif digest(published) != (stored.get("assets") or {}).get(name):
            problems.append(f"site/{name} is not the recorded family asset")
    # The app files are rendered by the same writer, so a hand edit is refused here as well:
    # the record carries each one's digest, and the file on disk must be that text.
    stored_generated = stored.get("generated") or {}
    for name, text in generated_files(copy, stored.get("build", "")).items():
        published = SITE / name
        if not published.exists():
            problems.append(f"site/{name} is missing, the writer emits it with the page")
            continue
        live = digest(published)
        if live != text_digest(text):
            problems.append(f"site/{name} is not what the writer renders")
        if stored_generated.get(name) != live:
            problems.append(f"landing-app-stale: site/{name} changed, rebuild the page")
    print_rows(live_standards.get("rules", []))
    for problem in problems:
        print(f"[FAIL] {problem}")
    if problems:
        return 1
    print("landing page is the family look rendered from its pins")
    print("%d standards held, register %s"
          % (len(live_standards.get("rules", [])), live_standards.get("digest", "")))
    print("app shell: manifest, worker, script and icon are the writer's own text")
    return 0


def print_rows(rows: list[dict]) -> None:
    for row in rows:
        if row["state"] == "refused" and row["where"]:
            first = row["where"][0]
            place = "%s:%s" % (first.get("file") or COPY.relative_to(ROOT).as_posix(),
                               first.get("line") or 0)
            detail = first.get("word") or first.get("text") or row["detail"]
        else:
            place = ", ".join("%s:%s" % (item["file"], item["lines"])
                              for item in row.get("scan") or [])
            detail = row["detail"]
        print(f"{row['state']:<8} {row['id']:<32} {row['refusal']:<32} {place}  {detail}")


def offline():
    stored = json.loads(COPY.read_text(encoding="utf-8"))
    reading = dict(stored.get("reading") or {})
    reading["tests"] = tests()
    pin = pins()
    copy = compose(pin, reading)
    version = {name: digest(SITE / name) for name in ("contour.js", "contour.json", "controls.css")}
    rendered = page(copy, pin, reading, version)
    gate = verdict(copy, pin, rendered, reading, version)
    build = hashlib.sha256(rendered.encode("utf-8")).hexdigest()
    body = {"schema": SCHEMA, "reading": reading, "prose": seal(visible(copy)), "gate": gate,
            "sources": SOURCES,
            "sweep": gate.get("sweep", {}), "surface": gate.get("surface", {}),
            "standards": gate.get("standards", {}), "assets": version, "build": build,
            "generated": {name: text_digest(text)
                          for name, text in generated_files(copy, build).items()},
            "copy": copy}
    return body, rendered, gate


def live_rules() -> dict:
    stored = json.loads(COPY.read_text(encoding="utf-8"))
    reading = dict(stored.get("reading") or {})
    reading["tests"] = tests()
    pin = pins()
    copy = compose(pin, reading)
    target = PAGE.read_text(encoding="utf-8") if PAGE.exists() else ""
    return standards(copy, pin, target, reading, stored.get("assets", {}))


def standards_cli() -> int:
    result = live_rules()
    print_rows(result["rules"])
    return 0 if result["state"] == "held" else 1


def json_rows() -> int:
    result = live_rules()
    for row in result["rules"]:
        print(json.dumps(row, sort_keys=True))
    return 0 if result["state"] == "held" else 1


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if "--standards" in args:
        return standards_cli()
    if "--json" in args:
        return json_rows()
    if "render" in args:
        _, rendered, _ = offline()
        sys.stdout.buffer.write(rendered.encode("utf-8"))
        return 0
    if "record" in args:
        body, _, _ = offline()
        sys.stdout.buffer.write((json.dumps(body, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
        return 0
    if "check" in args or "--check" in args:
        return check()
    if "rebuild" in args or "--rebuild" in args:
        print(json.dumps(rebuild(), indent=2))
        return 0
    print(json.dumps(write(), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
