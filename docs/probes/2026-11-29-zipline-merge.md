# 2026-11-29 Zipline merge

## What was asked

Owner, 2026-11-29, verbatim: "the deadlock classic vpk needs to use the live games zipline
abilities for npcs and troopers". The same turn set the install condition: "Install it over
the built pak only if the diff is confined to the keys your test covers; if it reaches
beyond them, do not install, leave the diff as the probe, and report exactly what else
moved."

## What changed

| File | Change |
|---|---|
| `classic/data.py` | `LIVE_ONLY_ABILITIES` names the three zipline keys, `merge_abilities` skips them, and the merge loop iterates `sorted(selected)` |
| `tests/test_data.py` | `test_zipline_abilities_keep_current_values` covers the three keys and one unaffected ability |
| `docs/DATA.md` | the exception is documented beside the roster and `hero_base` rules |
| `docs/probes/2026-11-29-zipline-merge.diff` | the retained controlled diff |

## Test first

The test failed before the exception:

```
FAIL: test_zipline_abilities_keep_current_values
AssertionError: '1' != 1
```

It passes after the change, and `python -m unittest tests.test_data` runs 14 tests with no
failure.

## The controlled diff

The comparison that isolates this change is the same pipeline with the exception switched
off against the same pipeline with it switched on, because both sides share one code version
and one template:

| Run | Digest | Changed lines | Hunks |
|---|---|---|---|
| exception off | `a01a1344fdfd2a9ae53eafeac27b730922b1e6c1c4bc5ade7402ba5f7366bf1e` | | |
| exception on | `8a01bcc9658f914fdcb6b8e0004f4a96c6317b539241fd3565a2f8b187aa2362` | 126 | 21 |

Every hunk belongs to `citadel_ability_zip_line`, `citadel_ability_trooper_zip_line` or
`citadel_ability_zipline_boost`. The reading is a mapping of each hunk's new-file line to
the nearest preceding top-level key, and it returns only those three names.

## The finding that withheld the install

The diff against the installed staging file `artifacts/reference/current/abilities.data.txt`
(sha256 `ecc1693f34b3345d322dec705b60538986bb343a670bfc696f2153b25acb42e5`) reaches 10,096
lines, so the install condition is not met and the pak was not replaced.

The cause is measured, not inferred. Two runs of the unmodified merge with identical inputs
and different Python hash seeds differ from each other:

| Run | Digest | Difference |
|---|---|---|
| `PYTHONHASHSEED=0` | `bc5905e9a6275289d11a16126022f9a2a09185ac09183efeb97cadc91452b4a8` | |
| `PYTHONHASHSEED=1` | `4b3a18c7b98dac85e1718cb9585b384c89beb65670688b2665fe17a10c00b7d8` | 9,663 lines, 264 hunks |

The loop iterated a set, so which ability merged first depended on the hash seed and the
nested subclass and enum handling carried that order into the output. With `sorted(selected)`
the same input produced one digest at seeds 0, 1 and 2:
`8a01bcc9658f914fdcb6b8e0004f4a96c6317b539241fd3565a2f8b187aa2362`.

The installed staging file therefore cannot be reproduced by the current code at all. It is
one arbitrary ordering of the merge, and the values that moved outside the zipline keys are
a property of that defect, not of this change. The moved classes include
`m_strDisableValue`, `m_strValue`, `m_iItemTier`, `_class`, `m_strPropertyName` and the
`m_subclassScaleFunction` blocks that the ordering rewrote.

## What is not measured

No compile, pack or install was run in this pass, by the owner's own condition. No client
load, tunnel join or civilian status was witnessed for this change. Whether the ordering
defect changes actual match behaviour is not measured, because the ability data was not
installed.

A determinism regression test is not in `tests/test_data.py`. The three-seed equality above
is a retained command reading on the owner's reference extraction, and a synthetic fixture
that reproduces the cross-key ordering effect was not found.
