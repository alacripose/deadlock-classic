# Status

Written 2026-11-28, updated 2026-11-30. This file is the only status list for Deadlock Classic.

| Area | State | Evidence | Limit |
|---|---|---|---|
| Landing page | built | `tools/landing.py`, `site/landing.json` | eleven standards held; `site/landing-evidence.jsonl` carries eleven located rows and `site/landing-standards.txt`, `site/landing-check.txt`, `site/landing-refusal.txt` are the captured transcripts |
| Family devkit | held | `classic/devkit.py`, `runlogs/cua-devkit/ledger.jsonl` | signed driver probe, no Axis ticket |
| Tool modules | built | `classic/` | unit tests only |
| Desktop UI | built | `classic/ui.py` | not opened on a Windows desktop |
| Steam lookup | built | real app manifest read on this host | no SteamCMD on PATH |
| SteamCMD plan | built | `classic/steam.py` | no download was run |
| Catalog checks | built | `classic/catalog.py` | no May 2024 catalog was present |
| Catalog content | missing | none | owner extraction required |
| Payload checks | built | `classic/payload.py` | no four-lane payload was present |
| Four-lane payload | missing | none | owner map content required |
| Data migration | run | `classic/data.py`, 59 unit tests | numeric fields and roster flags |
| CSDK13 staging | run | `Reduced_CSDK_13` content tree | staging only, no tracked copy |
| CSDK13 compile | run | two VData sources compiled | no map or model source |
| Addon VPK | built | `dist/deadlock_classic_dir.vpk`, 4,956,335 bytes | current compiled addon |
| Client install | run | `game/citadel/addons/pak03_dir.vpk`, matching SHA-256 | engine-managed file name |
| Addon runtime | partial | current process has a responsive `Deadlock` window | fresh log not captured; no gameplay witness |
| CI | passing on v0.1.0 | run 46154742136, four jobs | these changes are not pushed |
| Release | published | v0.1.0, run 46154787243 | tool archive only |
| Sites deployment | published | Pages run 46154742103 | site only |
| Dual signed match manifest | built | `classic/match.py`, `classic/signing.py` | no Debian host intake |
| Bot host report | built | `botfleet.host_report` | this host refuses four pieces |
| Resident state | built | `bots assign`, two resident directories | no Debian host |
| Player host gate | built | `bots up` refusal `bot-host-player-machine` | none |
| Bot client on Debian | not run | none | no host run |
| Tunnel matchmaking | not run | none | no tunnel opened |
| Played civilian match | not run | none | no match played |
| Comeback removal | applied | `native/DeadlockClassic.NoComeback`, eleven targets | no played match; the Debian run used the nine-target build |
| Comeback coverage check | built | `classic/comeback.py`, `comeback check`, 26 names seen | fifteen names allow-listed |
| Debian plugin write | blocked | `managed/plugins` owned by the copy's Windows uid, plugin `root:root` | needs root to replace the DLL |
| Launch resolver | fixed | `classic/session.py` `_ge_protons`, `tests/test_proton.py` | the steam-library tree still exits 1 on the host |

## Host reading, 2026-11-28

Steam lists app `1422450` and the Deadlock build `26986979`.
The install holds 331 VPK entries and `steam.inf`.
The reduced CSDK13 tree is present at build 6836.
SteamCMD was not on `PATH`.
These are local readings and no paths are recorded here.

## Local data VPK

| Field | Value |
|---|---|
| File | `dist/deadlock_classic_dir.vpk` |
| Bytes | 4,956,335 |
| SHA-256 | `7d020c2c8837e07be2a09c09774e3aa3c4d27e847defc0d425c701c48c3c44ea` |
| Entries | not enumerated in this pass |
| Ability bytes | not enumerated in this pass |
| Hero bytes | not enumerated in this pass |
| Localization bytes | not enumerated in this pass |
| Installed | `game/citadel/addons/pak03_dir.vpk` |
| Install digest | matches the VPK digest above |

## Migration counts

| Item | Count |
|---|---|
| Current hero entries | 68 |
| Shared heroes by `m_HeroID` | 36 |
| Copied hero stat values | 684 |
| Copied hero level values | 1,872 |
| Strict gold repairs | 216 |
| Current ability entries | 850 |
| Shared abilities by key | 437 |
| Copied ability properties | 11,120 |
| Copied ability upgrade bonuses | 244 |
| Copied item costs | 0 |

The 66 ability `_include` paths are source organization only.
The current VPK already holds the merged entries. The command removes the list and keeps all 850 root entries.
The May 2024 VPK has 37 heroes: 33 selectable, 24 available and 12 disabled.
The merge keeps 24 current heroes enabled. It disables 43: 32 absent from 2024 and 11 that 2024 disables.
`hero_base` is not a pickable hero and is left unchanged.

## First load and repair

The first launch reached `CitadelHeroData_t::PostLoad` and failed on a level 30 gold cost of 29,400.
The 2024 reference has levels 1 to 29.
The current schema has levels 1 to 36.
The merge copied the 2024 level 29 cost of 51,000 and left level 30 at 29,400.
The repair raises each non-increasing current-only value to one above the prior level.
Levels 30 to 36 now read 51,001 to 51,007.
The second launch of the earlier build had no `CitadelHeroData` assertion and the Deadlock window was responsive.
The corrected roster and localization build is installed and its current process has a responsive `Deadlock` window.
Its `console.log` has not been rewritten since the earlier shutdown, so no fresh data-load line is claimed.

The earlier log still reports missing hero reveal clips and some missing model textures.
Those errors name staging assets outside this data addon.
They are not a VData schema failure.

The sampled current item schema has no 2024 `m_nUpgradeSlotCost` field.
Item costs remain at current values.
No item cost was copied.

## What is claimed

The migration copies numeric 2024 hero stats, level costs and ability values into the current VData schema.
It never adds a field that the current template does not contain.
It copies the 2024 `m_bDisabled` state for shared heroes and disables every hero absent from 2024.
The CSDK13 build 6836 compiled both migrated sources.
The current VPK was built and installed as `pak03_dir.vpk` with a matching SHA-256.
The first load failure of the earlier build and its exact cause are recorded above.
The May 2024 reference came from the build's own `game/citadel/pak01_dir.vpk`. No content-addon copy is used.

## What is not claimed

No four-lane map exists.
No playable match was started.
No hero panel, shop or gameplay balance was measured.
No exact 2024 values exist for levels 30 to 36.
Those current-only levels use a monotonic repair.
No item cost migration exists for the sampled item schema.
No CUA or Axis receipt exists for this local build.
No public addon VPK release was published.
No CI run covers these local changes.
No fresh runtime log exists for the corrected roster and localization build.
No visual audit of the running game was completed.
