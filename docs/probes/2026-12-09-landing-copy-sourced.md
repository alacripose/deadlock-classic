# 2026-12-09 Landing copy, sourced

The owner read the published page and named five defects. This is the record of each repair.

## 1. Lines that made a claim with no source

Each line below was on the page and is gone. The reason is the file that refused it.

| Removed line | Reason |
|---|---|
| `state_line` "Four lanes drawn, tool published" | `docs/STATUS.md`: "Four-lane payload \| missing" |
| `lanes_heading` "Four lanes, one old patch" | the four lanes are not built |
| `lanes_body` "The original lane layout, rebuilt as a map addon" | no map addon exists |
| `lanes_caption` "Four lanes, drawn from the old map" | the drawing is not map content |
| `lane_*` "Upper left lane", "The fourth route into the centre" | the routes are a target, not map content |
| `roster_body` "Old heroes and items, recorded as catalog facts" | `docs/STATUS.md`: "Catalog content \| missing" |
| `numbers_body` "Balance values are data, and a diff names each move" | no such diff exists |
| `status_body` "The tool is built and the content is not" | `docs/STATUS.md`: "Addon VPK \| built" |
| `download_body` "The release carries the tool and the catalog facts" | release asset list holds the tool archive only |

Each surviving factual line names its file and its words in `SOURCES` in `tools/landing.py`.
The writer stores that map in `site/landing-copy.json` under `sources`.
The copy is composed from the map, so a claim without a source is a missing key.

## 2. What the release contains

The release body of `v0.1.0` says: "No Valve game files, VPKs or map payloads are included."
That is true of the tool archive, and the page now says "The tool archive holds no game files".

The addon VPK is a different file and it does carry game data.
`docs/probes/2026-11-29-zipline-data-source.md` lists its entries:
`scripts/abilities.vdata_c` 450,658 bytes, `scripts/heroes.vdata_c` 98,892 bytes,
`resource/localization/citadel_heroes/citadel_heroes_english.txt` 509,125 bytes,
and six panorama files. Those bytes come from the May 2024 build and from Valve text.
The old footer said "no bundled game files", which is false for that VPK.
It now says "Unofficial fan project. The addon carries game data."

## 3. The name

The title read "Deadlock Classic on Cee Ess Dee Kay thirteen". That is a phonetic spelling.
It reads "Deadlock Classic on csdk13", and the lede names `csdk13` as a code span.
The family prose register reads a code span as the word `code`, so the name keeps the
owner's spelling and no digit token is scanned as spoken prose.

## 4. The animated lanes

`074b83c:site/index.html` drew the figure with six routes, five nodes, two rings and the
core. `074b83c:site/styles.css` moved it: `animation: flow 14s linear infinite` on the
routes, dash array `5 9`, and `pulse 3.4s ease-out infinite` on the core.
The rewrite from 2026-12-08 kept four static marks and no figure.

The figure is back, cut from that page character for character.
The motion now answers a control: each lane row is a button, and a route flows while its
button is hovered or focused. The core pulses then too.
A `prefers-reduced-motion` block stops both.

`S5-no-unmotivated-motion` refused every `animation:` line by presence, which is why the
motion was dropped. The check now reads the selector, as it already did for `:hover`, and a
declaration line inside a block is not a selector. The rule text is unchanged.

## 5. Deadworks and the change in the tree

`dist/deadworks/deadworks-v0.6.6.zip` holds ten files: `deadworks.exe`,
four managed assemblies, two XML documents, one runtime configuration, `builtin/AdminPlugin.dll` and `citadel/cfg/deadworks_mem.jsonc`.
`docs/probes/2026-11-30-comeback-removal.md` records it as the dedicated server host,
launched as `deadworks.exe -dedicated -insecure` under Proton.

`classic/data.py` carries `LIVE_ONLY_ABILITIES` and `sorted(selected)`.
`docs/probes/2026-11-29-zipline-merge.md` records the change and why it is not installed:
the merged file moved 10,096 lines beyond the three keys, and the hash-seed ordering
defect is repaired by the sort.

Both are on the page, with their detail lines.

## Gates

- `python tools/landing.py --check`: exit 0, 11 standards held
- `python tools/prose_check.py`: 0 findings
- `python tools/secrets_gate.py --check`: 0 findings
