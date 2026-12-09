# 2026-12-09 Pack inventory

The owner asked what the mod VPK and the deadworks addon carry. This is the read of the
artifacts on disk, before any page text changed.

## Method

`dist/deadlock_classic_dir.vpk` was read with a Python parser for the VPK version 2 header and
tree. The entries, their lengths, their archive index and their data offsets are the values
below. Nothing was extracted, rebuilt or installed. `dist/deadworks/deadworks-v0.6.6.zip`
was read with `zipfile`. `git status --short` was empty, so no worktree change was part of
this read.

## The mod VPK

| Field | Value |
|---|---|
| File | `dist/deadlock_classic_dir.vpk` |
| Bytes | 4,956,335 |
| SHA-256 | `7d020c2c8837e07be2a09c09774e3aa3c4d27e847defc0d425c701c48c3c44ea` |
| Header | version 2, tree 644 bytes, data 4,955,455 bytes |
| Entries | 13 |
| Archive index | 32767 for every entry, so every entry is embedded in this file |
| Tree | extension, path and name strings; 18 bytes per entry; 644 bytes consumed |

| Entry | Bytes |
|---|---:|
| `scripts/abilities.vdata_c` | 450,658 |
| `scripts/heroes.vdata_c` | 98,892 |
| `resource/localization/citadel_heroes/citadel_heroes_english.txt` | 509,125 |
| `panorama/styles/classic_badge.vcss_c` | 1,577 |
| `panorama/styles/classic_tooltip.vcss_c` | 5,186 |
| `panorama/scripts/classic_badge.vjs_c` | 942 |
| `panorama/scripts/classic_diff.vjs_c` | 3,842,181 |
| `panorama/scripts/classic_tooltip.vjs_c` | 31,637 |
| `panorama/layout/ability_upgrades_panel.vxml_c` | 2,633 |
| `panorama/layout/citadel_ability_details_panel.vxml_c` | 3,643 |
| `panorama/layout/classic_badge.vxml_c` | 1,335 |
| `panorama/layout/tooltips/citadel_tooltip_ability_upgrade_button.vxml_c` | 2,096 |
| `panorama/layout/tooltips/citadel_tooltip_mod_details.vxml_c` | 5,550 |
| **Total** | **4,955,455** |

Group totals: two compiled VData scripts, 549,550 bytes; one Valve text file, 509,125 bytes;
ten compiled Panorama files, 3,896,780 bytes.

The localization entry is Valve text. It opens with `"lang"`, `"Language" "english"` and
`"Tokens"`, carries 24,706 quote marks in 6,583 lines, and is the 509,125-byte
`citadel_heroes_english.txt` already named in
`docs/probes/2026-11-29-zipline-data-source.md`. The two VData scripts are the compiled
migrated addon. The ten Panorama files are compiled layout, script and style files.

## The deadworks addon

`dist/deadworks/deadworks-v0.6.6.zip` is 5,500,136 bytes and holds 10 files.

| File | Bytes |
|---|---:|
| `game/bin/win64/deadworks.exe` | 2,793,984 |
| `game/bin/win64/managed/DeadworksManaged.dll` | 317,440 |
| `game/bin/win64/managed/DeadworksManaged.Api.dll` | 3,685,376 |
| `game/bin/win64/managed/DeadworksManaged.Game.dll` | 8,543,744 |
| `game/bin/win64/managed/Google.Protobuf.dll` | 485,472 |
| `game/bin/win64/managed/DeadworksManaged.Api.xml` | 1,731,490 |
| `game/bin/win64/managed/DeadworksManaged.Game.xml` | 8,689,797 |
| `game/bin/win64/managed/DeadworksManaged.runtimeconfig.json` | 377 |
| `game/bin/win64/managed/builtin/AdminPlugin.dll` | 32,256 |
| `game/citadel/cfg/deadworks_mem.jsonc` | 21,604 |
| **Total** | **26,301,540** |

The package is a dedicated server host, not a VPK. It carries the host binary, four managed
assemblies, two XML documents, one runtime configuration, one admin plugin and one memory
configuration. `docs/probes/2026-11-30-comeback-removal.md` records the launch as
`deadworks.exe -dedicated -insecure -game citadel +map dl_midtown` under GE-Proton.

## Where they land

- The VPK is installed as `game/citadel/addons/pak03_dir.vpk` in the client.
- The compiled addon tree is `game/citadel_addons/deadlock_classic`; the source tree is
  `content/citadel_addons/deadlock_classic`.
- The deadworks files keep their paths under the client's `game/` root, so
  `game/bin/win64/deadworks.exe` and `game/citadel/cfg/deadworks_mem.jsonc` sit beside the
  client files.

## Corrected values

- `dist/SHA256SUMS` now carries
  `7d020c2c8837e07be2a09c09774e3aa3c4d27e847defc0d425c701c48c3c44ea` for
  `deadlock_classic_dir.vpk`, which matches the file.
- `payload/manifest.json` now has a `vpk` object with the file, byte count, digest, the 13
  entry names and sizes, and a note that the six source files compile to five Panorama
  entries while the VPK also carries two VData entries and one Valve text file. The VPK is
  a local data build, not a package from the six sources alone. The six source rows now
  match the files on disk; two of them were stale (`classic_tooltip.js` is 32,521 bytes and
  `classic_tooltip.css` is 2,337 bytes).
- The two older landing notes now say the deadworks zip holds ten files, not eleven.

## What is not settled

- No artifact named `csdk13` exists in this repository. `csdk13` is the compiler tree
  (`Reduced_CSDK_13`, build 6836) named in `docs/CSDK13.md` and `docs/STATUS.md`. The VPK
  file is `deadlock_classic_dir.vpk`. The owner sentence "the mod VPK is named csdk13" is
  not a file name in this checkout. The page uses `csdk13` as the build tree name and shows
  the real file name beside it.
- No fresh client load and no played match exist for this VPK (`docs/STATUS.md`).
