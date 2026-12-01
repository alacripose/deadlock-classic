# 2026-11-30 comeback removal

## What was asked

Owner, 2026-11-30. The Deadlock Classic mod has to remove comeback mechanics from the game
entirely. The work runs from this Windows machine through the family codemode CUA dev kit. The
Debian machine keeps one job: it runs the server with the mod VPK.

## What the engine carries

The four comeback systems named on the community pages are the kill bounty, the income boost,
the soul urn and the rich-net-worth respawn penalty. A redirect arrived in November 2026: a share
of a kill's souls goes to the killer's team when the victim was ahead. A trailing-team gold
tick and an idol think bias sit beside them.

Every magnitude in those systems is exposed as a convar, so the plugin removes them and no
compiled resource is involved. `strings game/citadel/bin/win64/server.dll` holds 26 convar names
in this vocabulary: eleven carry a magnitude and are set, fifteen carry a threshold, a cadence or
an allocation of a set magnitude and are allow-listed with a reason. The same binary carries
eight schema-side comeback names no convar write reaches. `SCHEMA_SIDE` registers them; the check
refuses a registered name that leaves the binary and any unregistered `m_` comeback name inside
the scanned vocabulary. A schema name outside that vocabulary is not seen by the scan.

## The eleven magnitudes

| Convar | Engine default | Value held | Effect |
|---|---|---|---|
| `citadel_player_gold_comeback_multiplier` | 0.92 | 0.00 | no kill-bounty income multiplier for the team that is behind |
| `citadel_player_gold_comeback_npc_max_mutliplier_value` | 1.285 | 1.00 | an NPC award stops scaling past its base value |
| `citadel_tick_gold_deficit_max_multiplier` | 1.30 | 1.00 | no trailing-team gold tick amplification |
| `citadel_tick_gold_deficit_max_ratio` | 1.20 (floor 1.01) | 1.01 | the deficit ratio is held at the engine floor |
| `citadel_comeback_redirect_fraction` | 0.80 | 0.00 | no kill souls redirected to the killer's team |
| `citadel_secure_gold_behind_max_bonus` | 0.75 | 0.00 | no secure bonus for the team that is behind |
| `citadel_allow_biased_urn_pickups` | true | false | the urn no longer favours the trailing team |
| `citadel_player_spawn_time_rich_nw_penalty_min_ramp_pct` | 0 / 15 | 0.00 | respawn penalty ramp starts at zero |
| `citadel_player_spawn_time_rich_nw_penalty_max_ramp_pct` | 20 / 30 | 0.00 | respawn penalty ramp ends at zero |
| `citadel_player_spawn_time_rich_nw_penalty_min_ramp_extratime` | 6 | 0.00 | same, in extra time |
| `citadel_player_spawn_time_rich_nw_penalty_max_ramp_extratime` | 22 | 0.00 | same, in extra time |

The two values in the respawn rows are the Windows build and the Debian build. The deficit pair
was found by the first audit of this work: the first table zeroed
`citadel_player_gold_comeback_multiplier` and left the trailing-team tick at 1.30, which is the
same income system under another name.

## The fifteen names left alone

| Convar | Reason |
|---|---|
| `citadel_player_gold_comeback_killer_fraction` | allocation of a pool whose multiplier is zero |
| `citadel_player_gold_comeback_assister_ratio` | allocation of a pool whose multiplier is zero |
| `citadel_player_gold_comeback_npc_max_mutliplier_delta` | net worth gap at which a zeroed max multiplier is reached |
| `citadel_tick_gold_comeback_redirect_payout` | payout of a redirect whose fraction is zero |
| `citadel_comeback_redirect_max_ratio` | own-team ratio at which a zeroed redirect fraction is reached |
| `citadel_secure_gold_behind_max_delta` | net worth gap at which a zeroed secure bonus is reached |
| `citadel_golden_idol_balance_threshold` | urn bias disabled by `citadel_allow_biased_urn_pickups` |
| `citadel_golden_idol_balance_threshold_first_spawn` | urn bias disabled by `citadel_allow_biased_urn_pickups` |
| `citadel_player_spawn_time_rich_nw_penalty_min_ramp_behind_nw_pct` | threshold of a penalty whose ramp magnitudes are zero |
| `citadel_player_spawn_time_rich_nw_penalty_max_ramp_behind_nw_pct` | threshold of a penalty whose ramp magnitudes are zero |
| `citadel_player_spawn_time_rich_nw_penalty_min_ramp_gametime` | threshold of a penalty whose ramp magnitudes are zero |
| `citadel_player_spawn_time_rich_nw_penalty_max_ramp_gametime` | threshold of a penalty whose ramp magnitudes are zero |
| `citadel_trailingteam_bias_threshold_min` | threshold of a trailing-team bias whose deficit multiplier is held at 1.00 |
| `citadel_trailingteam_bias_threshold_max` | threshold of a trailing-team bias whose deficit multiplier is held at 1.00 |
| `citadel_idol_think_bias_interval` | cadence of a bias disabled by `citadel_allow_biased_urn_pickups` |

## What was built

| File | Purpose |
|---|---|
| `native/DeadlockClassic.NoComeback/NoComebackPlugin.cs` | the eleven-target table, a five-name watch table, applied at load and on startup, written to a record |
| `classic/comeback.py` | reads the table out of the C# file, scans `server.dll`, reports uncovered and absent names |
| `classic/cli.py` | `classic comeback check --source --dll` |
| `tests/test_comeback.py` | seven tests: the pinned table, the widened vocabulary, a clean pass, an uncovered refusal, an absent refusal, the allow-list shape, and that no allow-listed name is also a target |
| `artifacts/box-tools/run_nocomeback.py` | installs the built plugin and runs the Windows dedicated server for its record |

The record counts a target as applied only when its `after` value equals the target within
0.0005, so a refused `SetString` or a value the engine resets cannot be counted as applied. That
is what separates the current record from the first one, which counted a convar as applied
because it was found.

## What was measured

| Run | Result |
|---|---|
| `dotnet build`, `-c Release` | DLL sha256 `9f40f950024e398648a01d2fc91cdc74715ab404b85136105fac41c970ea9efa` |
| `python -m unittest tests.test_comeback` | 7 passed |
| `python -m unittest discover tests` | 158 passed, 18 skipped |
| `classic comeback check --dll server.dll` | ok, `found: 26`, `targets: 11`, `allowed: 15`, `uncovered: []`, `absent: []` |
| Windows server, startup | `applied: 11`, `missing: []`, schema `deadlock-classic.nocomeback/2` |
| Debian server, startup, nine-target build | `applied: 9`, `missing: []`, schema `deadlock-classic.nocomeback/1` |

The Windows record is `artifacts/probes/nocomeback-windows.json`. The nine-target record from the
same host is kept as `artifacts/probes/nocomeback-windows-9-targets.json`.

The watch table in the Windows record measures the convars the plugin does not set:

| Convar | Default | Min | Value after |
|---|---|---|---|
| `citadel_tick_gold_deficit_max_multiplier` | 1.300000 | none | 1.000000 |
| `citadel_tick_gold_deficit_max_ratio` | 1.200000 | 1.010000 | 1.010000 |
| `citadel_trailingteam_bias_threshold_min` | 0.000000 | none | 0.000000 |
| `citadel_trailingteam_bias_threshold_max` | 0.150000 | none | 0.150000 |
| `citadel_idol_think_bias_interval` | 10.000000 | none | 10.000000 |

## The Debian server

The server tree `/srv/packages/deadlock-win/Deadlock` starts under
`GE-Proton11-14-x86_64`, reaches the managed host, and applies the plugin. Its record was read
from `/srv/deadlock-classic/state/deadlock-classic/nocomeback.log` and captured as
`artifacts/probes/nocomeback-debian.json`. Every act was one signed driver call.

| Task | Act |
|---|---|
| `task-0365` | `install -m 644` of the built DLL into `managed/plugins`, SHA-256 checked at the destination |
| `task-0424` | launch of `deadworks.exe -dedicated -insecure -game citadel +map dl_midtown` under GE-Proton with `DOTNET_ROOT=Z:/home/alacrity/.dotnet-win` |
| `task-0427` | read of the plugin record, `applied: 9 of 9`, `missing: []` |
| `task-0430` | capture of that record into this repository |
| `task-0585` | stop of every server the session started, four processes, none left |

The nine-target DLL sits in that tree at SHA-256
`044ec59b6942e4bfde500a3a70a96622525c01ae800d00de75ad3092589a8dec`. The eleven-target DLL is in
the Windows install only: the Debian plugin directory is owned by the copy's Windows uid, its
plugin file is `root:root 0644`, and the driver's user cannot write there. That is
`debian-plugin-write-root-owned`, open, and the eleven-target build has no Debian run yet.

## The launch path on the machine

The project could not see Proton on the Debian host. `_proton()` looked at
`/opt/proton/proton`, the Steam `ubuntu12_64` path and `which proton`, while the host keeps its
runtime at `/opt/ge/GE-Proton11-14-x86_64/proton`. With no Proton found, `launch_server` ran the
Windows binary itself and refused `Exec format error`, so no server could start through the
project on that machine.

`_ge_protons()` now reads `/opt/ge` (or `DEADLOCK_CLASSIC_PROTON_ROOT`) and orders the candidates
by version, and `_launch` passes `DOTNET_ROOT` when `DEADLOCK_CLASSIC_DOTNET_ROOT` is set.
`tests/test_proton.py` covers the ordering, the missing root and the root override.

| Task | Act | Result |
|---|---|---|
| `task-0551` | `launch_server` before the fix | refusal `Exec format error` |
| `task-0571` | fixed `classic/session.py` installed on the machine project | sha256 `5ab32975...4c5c` at both ends |
| `task-0573` | `launch_server` after the fix | resolves `/opt/ge/GE-Proton11-14-x86_64/proton`, then `server-not-listening` on the steam-library tree |

The host process itself still runs the code it started on 2026-11-29, so the fix is on disk and
not yet in that process.

## The Steam library tree

The tree the host names as its game root does not start on this host whatever the mod does. The
engine exits 1 after five lines of Proton output: with `addons/pak03_dir.vpk` renamed out of the
way, and again with `STEAM_COMPAT_DATA_PATH` pointing at a fresh `/home/alacrity/.proton/classic-a`.
Its `deadworks.exe`, `server.dll`, `pak01_dir.vpk` and `addons/pak03_dir.vpk` are byte-identical
to the server tree that boots.

Files changed on that tree while it was being diagnosed, all as driver calls and all reversible:
`game/citadel/gameinfo.gi` (the addon search paths, backups `gameinfo.gi.before-nocomeback` and
`gameinfo.gi.mine-before`), `game/steam_appid.txt`, `game/core/cfg/boot.vcfg`,
`game/citadel/cfg/boot.vcfg`, `game/citadel/cfg/citadel_hero_settings.lst`, and
`game/citadel/addons/pak01_dir.vpk`. None of them changed the exit code.

The condition is recorded as `steam-library-engine-exits-1`, open, and it is not caused by the
comeback table.

## Limits

No match was played, so the removal is proven at load and not at a comeback moment. The evidence
is the convar read after the write, on two builds and two hosts.

Eight schema-side comeback names sit in the binary and are not convars, so no convar write sets
them: `m_nComebackBonusHealth`, `m_nComebackBonusHealthCritical`, `m_iComebackBounty`,
`m_flComebackWeightScale_Trailing_1`, `m_flComebackWeightScale_Trailing_2`,
`m_flTrailingBonusFullDeficitPercent`, `m_nKothTrailingBonusGold`, `m_nKothTrailingTeam`. Which
maps reach them is not measured; `SCHEMA_SIDE` registers all eight, a name that leaves the binary
fails as `comeback-field-absent`, and an unregistered name inside the scanned vocabulary fails as
`comeback-field-uncovered`. A name outside that vocabulary is not seen.

Hot reload was observed on Windows only.
