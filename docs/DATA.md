# Catalog data

The catalog holds the May 2024 sandbox as facts.
It is a JSON file at `catalog/catalog.json` when a local build exists.
That path is git ignored.
The committed example is empty on purpose.

## Shape

| Field | Meaning |
|---|---|
| `schema` | `deadlock-classic.catalog/1` |
| `source.build` | `may-2024` |
| `source.provenance` | A short note on where the facts came from |
| `source.captured` | The capture date |
| `source.digest` | SHA-256 of the catalog without this field |
| `lanes` | Always `4` |
| `heroes` | Hero id, name, role, base stats and abilities |
| `items` | Item id, name, slot, tier, cost and stats |
| `balance` | Flat numeric values for the May 2024 build |

Stats are numbers.
Ids are lowercase slugs.
The checker refuses duplicate ids, unknown slots, negative costs and absolute paths in provenance. It also refuses a lane count other than four.

## Provenance

The owner extraction stays outside this repository.
Only derived facts enter the catalog.
No Valve art, audio, text block, map or VPK is copied.

A catalog is not a game file.
It is a table of names and numbers with a stated source.
The build step turns that table into addon data.

## Checks

```sh
python -m classic.cli catalog check catalog/catalog.json --require-content
python -m classic.cli catalog fingerprint catalog/catalog.json
python -m classic.cli catalog diff catalog/may-2024.json catalog/current.json
```

`diff` names added, removed and changed heroes and items.
It also names balance keys that moved.
The diff is a review aid, not a game-side test.

## VData migration

The data command merges numeric 2024 values into a current VData template.
It matches heroes by `m_HeroID` and abilities by top-level key.
It never adds a field that the current template does not contain.
It raises current-only gold levels until every hero gold sequence is strictly increasing.
It copies the 2024 `m_bDisabled` state for shared heroes and disables every current hero absent from 2024.
It leaves `hero_base` unchanged because it is not a pickable hero.
It leaves the three zipline abilities on the current template values: `citadel_ability_zip_line`,
`citadel_ability_trooper_zip_line` and `citadel_ability_zipline_boost`. The owner requires the
live game's zipline ability for NPCs and troopers, so the 2024 numbers are not merged into those
keys. `classic/data.py` names them in `LIVE_ONLY_ABILITIES`, `tests/test_data.py` refuses a merge
that changes them, and `docs/probes/2026-11-29-zipline-merge.md` carries the diff.
The May 2024 VPK has 37 heroes: 24 available, 9 selectable but disabled, and 4 not selectable.
The merged current tree keeps 24 enabled and disables 43.
The 66 ability `_include` paths are source organization only.
The current VPK already holds the merged entries. The command removes the list and keeps all 850 root entries.
The sampled current item schema has no 2024 cost field.
Item costs remain at current values.

The 2024 reference comes from the build's own `game/citadel/pak01_dir.vpk`.
The content-addon copy from another project is not a source.
The localization command stages only the original English tokens under `payload/resource/localization` and copies no Valve text file.

```sh
python -m pip install -r requirements.txt
python -m classic.cli data migrate --kind heroes --template CURRENT.vdata --reference MAY_2024.vdata --out OUT.vdata
python -m classic.cli data migrate --kind abilities --template CURRENT.vdata --reference MAY_2024.vdata --out OUT.vdata
python -m classic.cli data localization --reference payload/resource/localization --csdk CSDK_ROOT
```

## Missing piece

The catalog extraction is not tracked in this repository.
The data migration reads local owner extractions and writes an untracked compiled addon.
Until the catalog is supplied, the JSON catalog stays empty.
