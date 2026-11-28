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
The checker refuses duplicate ids, unknown slots, negative costs, absolute paths in provenance and a lane count other than four.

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

## Missing piece

The May 2024 extraction is not in this workspace.
Until it is supplied, the catalog is empty and no balance work can be checked.
