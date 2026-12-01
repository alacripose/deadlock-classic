import re
import subprocess
import tempfile
from pathlib import Path

from . import vpk
from .errors import Refusal

LAYOUTS = (
    "panorama/layout/citadel_ability_details_panel.vxml_c",
    "panorama/layout/tooltips/citadel_tooltip_mod_details.vxml_c",
    "panorama/layout/ability_upgrades_panel.vxml_c",
    "panorama/layout/tooltips/citadel_tooltip_ability_upgrade_button.vxml_c",
)
OUTPUTS = tuple(path.replace(".vxml_c", ".xml") for path in LAYOUTS)
INCLUDE = "file://{resources}/styles/classic_tooltip.css"
SCRIPTS = (
    "file://{resources}/scripts/classic_diff.js",
    "file://{resources}/scripts/classic_tooltip.js",
)
BADGE = (
    '\t\t<Panel id="ClassicMsg" class="ClassicMsg">\n'
    '\t\t\t<Label class="ClassicIcon" text="C" />\n'
    '\t\t\t<Label class="ClassicText" text="#DeadlockClassic_Tooltip_Modified" />\n'
    "\t\t</Panel>\n"
)


def add_style(text):
    if INCLUDE in text:
        return text
    end = text.find("</styles>")
    if end < 0:
        raise Refusal("panorama-styles", "layout has no styles block")
    return text[:end] + '\t<include src="' + INCLUDE + '" />\n' + text[end:]


def add_badge(text):
    if 'id="ClassicMsg"' in text:
        return text
    pattern = re.compile(r'(?P<block>[ \t]*<Panel id="BrawlMsg">.*?</Panel>)', re.S)
    match = pattern.search(text)
    if not match:
        raise Refusal("panorama-brawl", "layout has no BrawlMsg panel")
    return text[: match.end()] + "\n" + BADGE + text[match.end() :]


def add_scripts(text):
    missing = [item for item in SCRIPTS if item not in text]
    if not missing:
        return text
    block = "".join('\t\t<include src="' + item + '" />\n' for item in missing)
    end = text.find("</scripts>")
    if end >= 0:
        return text[:end] + block + text[end:]
    end = text.find("</styles>")
    if end < 0:
        raise Refusal("panorama-styles", "layout has no styles block")
    end += len("</styles>")
    return text[:end] + "\n\t<scripts>\n" + block + "\t</scripts>" + text[end:]


def inject_layout(text, badge=True):
    text = add_scripts(add_style(text))
    return add_badge(text) if badge else text


def decompile(stock_vpk, folder, tool=None):
    command = [
        str(vpk.find(tool)),
        "-i",
        str(stock_vpk),
        "-f",
        ",".join(LAYOUTS),
        "-d",
        "-o",
        str(folder),
    ]
    result = subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=180)
    if result.returncode != 0:
        raise Refusal(
            "panorama-decompile",
            "Source2Viewer returned " + str(result.returncode),
            output=(result.stdout + result.stderr)[-2000:],
        )
    found = [folder / relative for relative in OUTPUTS]
    missing = [str(path) for path in found if not path.is_file()]
    if missing:
        raise Refusal("panorama-layout-absent", "stock tooltip layouts were not extracted", missing=missing)
    return found


def inject(stock_vpk, csdk, addon="deadlock_classic", tool=None):
    stock_vpk = Path(stock_vpk)
    if not stock_vpk.is_file():
        raise Refusal("panorama-vpk-absent", "stock VPK is missing", path=str(stock_vpk))
    content = Path(csdk) / "content" / "citadel_addons" / addon
    with tempfile.TemporaryDirectory(prefix="deadlock-classic-layout-") as folder:
        sources = decompile(stock_vpk, Path(folder), tool=tool)
        written = []
        for source in sources:
            relative = source.relative_to(folder)
            target = content / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            text = source.read_text(encoding="utf-8-sig")
            badge = "citadel_ability_details_panel" in source.name or "citadel_tooltip_mod_details" in source.name
            target.write_text(inject_layout(text, badge=badge), encoding="utf-8")
            written.append(str(target))
    return {
        "addon": addon,
        "stock": str(stock_vpk),
        "layouts": len(written),
        "files": written,
    }
