#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
PINS = SITE / "landing.json"
COPY = SITE / "landing-copy.json"
PAGE = SITE / "index.html"
SHELL = ROOT.parent / "popit-shell"
CONTOUR = SHELL / "contour.json"
ENGINE = SHELL / "ui" / "contour.js"
CONTROLS = SHELL / "ui" / "controls.css"
SCHEMA = "deadlock-classic.landing-copy/1"


def pins() -> dict:
    return json.loads(PINS.read_text(encoding="utf-8"))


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
    shape = json.loads(CONTOUR.read_text(encoding="utf-8"))
    source = str(shape.get("source", ""))
    for prefix in ("F:/Documents/", "F:\\Documents\\", "C:/Users/", "C:\\Users\\"):
        if prefix in source:
            source = source.split(prefix, 1)[1]
    shape["source"] = source
    (SITE / "contour.json").write_text(json.dumps(shape, indent=2) + "\n", encoding="utf-8")
    shutil.copyfile(CONTROLS, SITE / "controls.css")


def resolution(text: str) -> str:
    found = re.search(r"(\d+x\d+)", text or "")
    return found.group(1) if found else "unknown"


def compose(pin: dict, reading: dict) -> dict[str, str]:
    count = reading["tests"]
    host = reading["host"] or "the Debian host"
    virt = "a physical host" if reading["virt"] in ("", "none") else reading["virt"]
    return {
        "title": "Deadlock Classic on CSDK13",
        "description": "A community rebuild of the May 2024 Deadlock sandbox on CSDK13",
        "eyebrow": "CSDK13, May 2024, four lanes",
        "headline": "Deadlock Classic",
        "lede": "Four lanes, old heroes, old items and old balance on CSDK13",
        "cta_tool": "Get the tool",
        "cta_status": "Read the status",
        "fine": "No game files are bundled and a Steam copy is required",
        "lanes_title": "Four lanes",
        "lanes_body": "The original lane layout returns as a CSDK13 map addon",
        "roster_title": "May 2024 roster",
        "roster_body": "Heroes and items from the old build, recorded as catalog facts",
        "numbers_title": "May 2024 numbers",
        "numbers_body": "Balance values are data and a diff names every stat that moved",
        "client_title": "Thin client",
        "client_body": "Built for the stripped client that mounts CSDK13 addons",
        "build_title": "Family tools, no fork",
        "build_body": "The tool stages content and calls the real resource compiler",
        "status_title": "What exists today",
        "status_body": "The tool is built and the May 2024 data is not",
        "download_title": "Tool first, content when ready",
        "download_body": "The release carries the tool and the original catalog facts",
        "download_fine": "No playable four-lane build is offered today",
        "cta_release": "Latest release",
        "cta_source": "Source",
        "faq_title": "Questions",
        "machine_title": "The machine reading",
        "machine_body": f"{host} answered as {virt} and the Axis returned {reading['axis']}",
        "machine_note": f"TLS {reading['tls']} and the driver task is in the ledger",
        "sweep_line": f"Sweep {pin['sweep']['digest']} row {pin['sweep']['row']}",
        "sweep_note": "Three family stages are held",
        "footer": "Unofficial fan project with no bundled game files",
        "license": "MIT licence",
        "nav_sandbox": "Sandbox",
        "nav_build": "Build",
        "nav_status": "Status",
        "nav_faq": "FAQ",
        "rows_note": f"{count} unit tests cover the tool suite",
    }


def visible(copy: dict[str, str]) -> list[str]:
    return [value for value in copy.values() if value]


def seal(texts: list[str]) -> str:
    return hashlib.sha256("\n".join(texts).encode("utf-8")).hexdigest()


def prose(texts: list[str], sweep: dict | None = None) -> dict:
    path = SHELL / "tools" / "cua_devkit" / "prose.py"
    if not path.is_file():
        raise SystemExit("landing-prose-missing: the devkit prose register is not on disk")
    spec = importlib.util.spec_from_file_location("cua_devkit_prose", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    gate = module.check(texts, sweep=sweep)
    if gate.get("state") != "held":
        detail = "; ".join(gate.get("problems", [])[:4])
        raise SystemExit(f"landing-prose-refused: {detail or 'the register did not hold'}")
    return gate


def page(copy: dict[str, str], pin: dict, reading: dict, version: dict[str, str]) -> str:
    count = reading["tests"]
    cards = "\n".join(
        f"""      <article class="card surface" data-contour="card">
        <span class="card-index">{index:02d}</span>
        <h3>{copy[f'{key}_title']}</h3>
        <p>{copy[f'{key}_body']}</p>
      </article>""" for index, key in enumerate(("lanes", "roster", "numbers", "client"), 1))
    rows = "\n".join(
        f"""            <tr><td>{name}</td><td><span class="pill {state}">{state}</span></td><td>{label.format(tests=count)}</td></tr>"""
        for name, state, _, label in pin["rows"])
    checklist = "\n".join(f"          <li>{item}</li>" for item in pin["checklist"])
    faq = "\n".join(
        f"""        <details>
          <summary>{question}</summary>
          <p>{answer}</p>
        </details>""" for question, answer in pin["faq"])
    nav = "\n".join(f'      <a href="{href}">{copy[f"nav_{href[1:]}"]}</a>'
                    for href, _ in pin["nav"])
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{copy['title']}</title>
<meta name="description" content="{copy['description']}">
<meta name="theme-color" content="#0b0906">
<link rel="stylesheet" href="controls.css">
<style>
  :root {{
    --paper: #d9c9a6;
    --brass: #b08d57;
    --brass-lit: #e2c188;
    --ink: #0b0906;
    --panel: #14100b;
    --line: rgba(176, 141, 87, 0.32);
    --text: var(--paper);
    --title: #f2d9a8;
    --primary: var(--brass);
    --emphasis: var(--brass-lit);
  }}
  * {{ box-sizing: border-box; }}
  html, body {{ margin: 0; background: var(--ink); }}
  body {{
    background: radial-gradient(1200px 620px at 18% -10%, #1d1710 0%, var(--ink) 62%);
    color: var(--paper);
    font: 16px/1.6 Georgia, "Times New Roman", serif;
  }}
  main {{ max-width: 1060px; margin: 0 auto; padding: 34px 26px 90px; }}
  .surface {{ position: relative; background: none; }}
  .surface::before {{
    content: "";
    position: absolute;
    inset: 0;
    z-index: 0;
    clip-path: var(--clip, none);
    background:
      linear-gradient(180deg, rgba(176, 141, 87, 0.10), rgba(176, 141, 87, 0.02) 70%, transparent),
      var(--panel);
  }}
  .surface > * {{ position: relative; z-index: 1; }}
  .contour-frame {{ position: absolute; inset: 0; z-index: 2; width: 100%; height: 100%; pointer-events: none; overflow: visible; }}
  .contour-frame path {{ stroke: rgba(176, 141, 87, 0.55); fill: none; }}
  .surface:hover .contour-frame path {{ stroke: var(--brass-lit); }}
  .nav {{ display: flex; flex-wrap: wrap; gap: 14px; align-items: center; justify-content: space-between; }}
  .brand {{ display: flex; align-items: center; gap: 10px; font: 600 14px/1.2 "Segoe UI", system-ui, sans-serif; letter-spacing: 0.14em; text-transform: uppercase; color: var(--paper); }}
  .mark {{ width: 30px; height: 30px; color: var(--brass-lit); }}
  .nav-links {{ display: flex; flex-wrap: wrap; gap: 16px; }}
  .nav-links a {{ color: var(--brass-lit); text-decoration: none; font: 600 12px/1.4 "Segoe UI", system-ui, sans-serif; letter-spacing: 0.16em; text-transform: uppercase; }}
  .nav-links a:hover {{ color: var(--title); }}
  .eyebrow, h2 {{
    margin: 0 0 12px;
    font: 600 12px/1.4 "Segoe UI", system-ui, sans-serif;
    letter-spacing: 0.22em;
    text-transform: uppercase;
    color: var(--brass);
  }}
  h1 {{ margin: 0 0 14px; font-size: clamp(38px, 7vw, 72px); line-height: 1.02; font-weight: 400; letter-spacing: -0.02em; }}
  h1 em {{ font-style: normal; color: var(--brass-lit); }}
  .lede {{ margin: 0 0 26px; max-width: 60ch; font-size: 19px; color: #cbb894; }}
  .hero {{ padding: 34px 0 16px; }}
  .actions, .links {{ display: flex; flex-wrap: wrap; gap: 12px; margin-top: 22px; }}
  .links a {{ display: inline-block; padding: 12px 22px; text-decoration: none; }}
  .links a span {{ font: 600 14px/1 "Segoe UI", system-ui, sans-serif; color: var(--brass-lit); }}
  .links a:hover span {{ color: var(--title); }}
  .fine {{ margin: 18px 0 0; font: 12px/1.6 "Segoe UI", system-ui, sans-serif; color: #857257; }}
  section {{ margin-top: 58px; }}
  .grid {{ display: grid; gap: 18px; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); }}
  .card {{ padding: 20px 22px 22px; }}
  .card-index {{ font: 600 11px/1 "Segoe UI", system-ui, sans-serif; letter-spacing: 0.2em; color: var(--brass); }}
  .card h3 {{ margin: 12px 0 8px; font-size: 18px; font-weight: 400; color: var(--brass-lit); }}
  .card p {{ margin: 0; font-size: 15px; color: #cbb894; }}
  .panel {{ padding: 18px 22px; }}
  .table-wrap {{ overflow-x: auto; }}
  table {{ width: 100%; border-collapse: collapse; font: 14px/1.5 Consolas, ui-monospace, monospace; }}
  th {{ text-align: left; padding: 9px 6px; border-bottom: 1px solid var(--line); color: var(--brass); font-size: 11px; letter-spacing: 0.16em; text-transform: uppercase; }}
  td {{ padding: 10px 6px; border-bottom: 1px solid rgba(176, 141, 87, 0.16); color: #cbb894; }}
  td:first-child {{ color: var(--paper); }}
  .pill {{ display: inline-block; padding: 2px 8px; border: 1px solid var(--line); font-size: 12px; }}
  .pill.built, .pill.applied, .pill.published {{ color: #c9ef63; border-color: rgba(201, 239, 99, 0.4); }}
  .pill.run {{ color: var(--brass-lit); }}
  .pill.partial {{ color: #e0c58a; }}
  .split {{ display: grid; gap: 22px; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); align-items: start; }}
  .checklist {{ margin: 14px 0 0; padding: 0; list-style: none; }}
  .checklist li {{ padding: 7px 0 7px 22px; position: relative; color: #cbb894; font-size: 15px; border-bottom: 1px solid rgba(176, 141, 87, 0.12); }}
  .checklist li::before {{ content: "+"; position: absolute; left: 2px; color: var(--brass-lit); }}
  .terminal {{ padding: 16px 20px; }}
  .terminal-bar {{ display: flex; align-items: center; gap: 8px; margin-bottom: 12px; font: 11px/1 "Segoe UI", system-ui, sans-serif; letter-spacing: 0.18em; text-transform: uppercase; color: var(--brass); }}
  .terminal-bar .dot {{ width: 8px; height: 8px; border: 1px solid var(--line); border-radius: 0; }}
  .terminal pre {{ margin: 0; font: 13px/1.9 Consolas, ui-monospace, monospace; color: #d6c3a0; overflow-x: auto; }}
  .terminal .c {{ color: var(--brass-lit); }}
  .terminal .dim {{ color: #857257; }}
  .faq details {{ border-bottom: 1px solid rgba(176, 141, 87, 0.18); padding: 14px 2px; }}
  .faq summary {{ cursor: pointer; color: var(--paper); font-size: 17px; }}
  .faq p {{ margin: 10px 0 0; color: #cbb894; max-width: 70ch; }}
  footer {{ margin-top: 64px; display: flex; flex-wrap: wrap; gap: 18px; justify-content: space-between; font: 12px/1.7 "Segoe UI", system-ui, sans-serif; color: #857257; }}
  .foot-links {{ display: flex; flex-wrap: wrap; gap: 16px; }}
  a {{ color: var(--brass-lit); }}
</style>
</head>
<body>
<main>
  <header class="nav">
    <a class="brand" href="#top"><svg class="mark" viewBox="0 0 40 40" aria-hidden="true"><path d="M20 3 37 20 20 37 3 20Z" fill="none" stroke="currentColor" stroke-width="2"/><path d="M20 10v20M10 20h20" stroke="currentColor" stroke-width="2"/><circle cx="20" cy="20" r="3.4" fill="currentColor"/></svg><span>{copy['headline']}</span></a>
    <nav class="nav-links">
{nav}
    </nav>
    <a class="popit-button surface" data-contour="card" href="{pin['release']}"><span>{copy['cta_release']}</span></a>
  </header>

  <section class="hero" id="top">
    <p class="eyebrow">{copy['eyebrow']}</p>
    <h1>Deadlock<br><em>Classic</em></h1>
    <p class="lede">{copy['lede']}</p>
    <div class="links">
      <a class="popit-button surface" data-contour="card" href="#download"><span>{copy['cta_tool']}</span></a>
      <a class="popit-button surface" data-contour="card" href="#status"><span>{copy['cta_status']}</span></a>
    </div>
    <p class="fine">{copy['fine']}</p>
  </section>

  <section id="sandbox">
    <p class="eyebrow">{copy['lanes_title']}</p>
    <h2>Four lanes, one old patch</h2>
    <div class="grid">
{cards}
    </div>
  </section>

  <section class="split" id="build">
    <div>
      <p class="eyebrow">{copy['build_title']}</p>
      <h2>{copy['build_title']}</h2>
      <p>{copy['build_body']}</p>
      <ul class="checklist">
{checklist}
      </ul>
    </div>
    <div class="terminal surface" data-contour="card">
      <div class="terminal-bar"><span class="dot"></span><span class="dot"></span><span>deadlock-classic</span></div>
      <pre><span class="c">$</span> python -m classic.cli doctor
<span class="dim">steam roots, app state, CSDK13</span>
<span class="c">$</span> python -m classic.cli catalog check catalog/catalog.json
<span class="dim">heroes, items, balance, lanes</span>
<span class="c">$</span> python -m classic.cli payload check payload
<span class="dim">size and sha256 for every file</span>
<span class="c">$</span> python -m classic.cli stage --payload payload
<span class="dim">content/citadel_addons/deadlock_classic</span>
<span class="c">$</span> python -m classic.cli compile
<span class="dim">resourcecompiler, then game/citadel_addons</span></pre>
    </div>
  </section>

  <section id="status">
    <p class="eyebrow">{copy['nav_status']}</p>
    <h2>{copy['status_title']}</h2>
    <p>{copy['status_body']}</p>
    <div class="table-wrap surface panel" data-contour="card">
      <table>
        <thead><tr><th>Part</th><th>State</th><th>Evidence</th></tr></thead>
        <tbody>
{rows}
        </tbody>
      </table>
    </div>
    <p class="fine">{copy['rows_note']}</p>
    <p class="fine">{copy['sweep_line']}. {copy['sweep_note']}</p>
  </section>

  <section id="download">
    <p class="eyebrow">Download</p>
    <h2>{copy['download_title']}</h2>
    <p>{copy['download_body']}</p>
    <div class="links">
      <a class="popit-button surface" data-contour="card" href="{pin['release']}"><span>{copy['cta_release']}</span></a>
      <a class="popit-button surface" data-contour="card" href="{pin['repo']}"><span>{copy['cta_source']}</span></a>
    </div>
    <p class="fine">{copy['download_fine']}</p>
  </section>

  <section id="faq">
    <p class="eyebrow">{copy['nav_faq']}</p>
    <h2>{copy['faq_title']}</h2>
    <div class="faq">
{faq}
    </div>
  </section>

  <section>
    <p class="eyebrow">{copy['machine_title']}</p>
    <div class="surface panel" data-contour="card">
      <p>{copy['machine_body']}</p>
      <p class="fine">{copy['machine_note']}</p>
    </div>
  </section>

  <footer>
    <p>{copy['footer']}</p>
    <div class="foot-links">
      <a href="{pin['repo']}">GitHub</a>
      <a href="{pin['license']}">{copy['license']}</a>
    </div>
  </footer>
</main>
<script type="module">
  import {{ loadContour, fillContours }} from "./contour.js?v={version['contour.js'][:10]}";
  await loadContour("./contour.json?v={version['contour.json'][:10]}");
  fillContours(document);
  new ResizeObserver(() => fillContours(document)).observe(document.body);
</script>
</body>
</html>
"""


def write(machine: dict | None = None) -> dict:
    pin = pins()
    missing = evidence(pin)
    if missing:
        raise SystemExit("landing-evidence-absent: " + ", ".join(missing))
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
    gate = prose(texts, pin.get("sweep"))
    copy_assets()
    version = {name: hashlib.sha256((SITE / name).read_bytes()).hexdigest()
               for name in ("contour.js", "contour.json", "controls.css")}
    build = hashlib.sha256(page(copy, pin, values, version).encode("utf-8")).hexdigest()
    body = {"schema": SCHEMA, "reading": values, "prose": seal(texts), "gate": gate,
            "assets": version, "build": build, "copy": copy}
    SITE.mkdir(parents=True, exist_ok=True)
    COPY.write_text(json.dumps(body, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    PAGE.write_text(page(copy, pin, values, version), encoding="utf-8")
    return {"state": "held", "build": build, "prose": body["prose"], "tests": values["tests"],
            "host": values["host"], "axis": values["axis"], "tls": values["tls"],
            "task": values["task"], "page": PAGE.relative_to(ROOT).as_posix()}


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
    target = PAGE.read_text(encoding="utf-8") if PAGE.exists() else ""
    if not target:
        problems.append("site/index.html is missing")
    elif target != page(copy, pin, reading, stored.get("assets", {})):
        problems.append("site/index.html is stale against its copy")
    for name in ("contour.js", "contour.json", "controls.css"):
        published = SITE / name
        if not published.exists():
            problems.append(f"site/{name} is missing")
        elif hashlib.sha256(published.read_bytes()).hexdigest() != (stored.get("assets") or {}).get(name):
            problems.append(f"site/{name} is not the recorded family asset")
    for problem in problems:
        print(f"[FAIL] {problem}")
    if problems:
        return 1
    print("landing page is the family look rendered from its pins")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if "--check" in args:
        return check()
    print(json.dumps(write(), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
