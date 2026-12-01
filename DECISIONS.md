# Decisions

Append-only. Each entry names its source and its consequence.

## D-01 — Bot clients run on the Debian host, never on the player machine

**Source:** owner, 2026-11-29, verbatim: "the bots are supposed to have their clients ran on
the debian system not the players main computer they're part of the custom dual signed
matchmaking over cloudflare tunnels we'll use for deadlock classic. this is so we can have
persistent civilian heroes that the player can go back to and continue fighting and
improving".

**Consequence:** `bots up` defaults to the Debian host and refuses
`bot-host-player-machine`. The player machine builds and verifies a manifest and sends it
through `bots request`. A local client is a development harness behind
`--host local-dev --allow-local-dev`.

## D-02 — The match manifest carries two signatures from two keys

**Source:** owner, 2026-11-29 (dual signed matchmaking), and the family signing convention
in `popit-shell/envelope.py` (canonical JSON, Ed25519, PEM SPKI, trust registry).

**Consequence:** `deadlock-classic.match/1` signs one byte string with `popit-publisher` and
with `restore-stream`. One signature is `signature-absent` and one key used twice is
`signature-not-dual`. A key stays untrusted until a trust file names it.

## D-03 — A resident is a directory, not a process

**Source:** owner, 2026-11-29 (persistent civilian heroes a player can return to).

**Consequence:** every resident slot carries `state_dir` under
`/var/lib/deadlock-classic/residents/<resident_id>`, written before its client starts.
Restarting a client does not replace the resident.

## D-04 — The launcher environment is part of the launch contract

**Source:** measured 2026-11-29. A client launched with the SDK argument list but without
`VPROJECT` created a window, which was moved to `-32000,-32000`, then exited inside eight
seconds with no `console.log`.

**Consequence:** `classic/bots.py` reads every `set NAME=value` line from the SDK `.bat` and
passes it as the client environment. An exit inside the settle window is recorded as
`bot.exited` with its return code and any new dump, never as ready.

## D-05 — The zipline abilities keep current values, and the ability merge has an order

**Source:** owner, 2026-11-29, verbatim: "the deadlock classic vpk needs to use the live games
zipline abilities for npcs and troopers". Measured 2026-11-29: two runs of the unmodified
`data migrate --kind abilities` with `PYTHONHASHSEED=0` and `PYTHONHASHSEED=1` produced
different digests and 9,663 differing lines from identical inputs.

**Consequence:** `LIVE_ONLY_ABILITIES` names `citadel_ability_zip_line`,
`citadel_ability_trooper_zip_line` and `citadel_ability_zipline_boost`, and `merge_abilities`
leaves them on the current template. `merge_abilities` iterates `sorted(selected)`, so three
hash seeds produce `8a01bcc9658f914fdcb6b8e0004f4a96c6317b539241fd3565a2f8b187aa2362`. The
controlled diff is 126 lines in 21 hunks, all inside those three blocks. The installed pak03
was not replaced, because its staging file cannot be reproduced by the ordered merge and the
diff against it reaches 10,096 lines outside the three keys.

**Evidence:** `docs/probes/2026-11-29-zipline-merge.md` and
`docs/probes/2026-11-29-zipline-merge.diff`.

## D-06 — Comeback mechanics are removed at their magnitudes

**Source:** owner, 2026-11-30, verbatim: "The mod should remove comeback mechanics entirely
from the game."

**Consequence:** the plugin holds every comeback magnitude the engine exposes as a convar. The
shipped binary also carries eight schema-side comeback names that a convar write cannot set
(`m_nComebackBonusHealth`, `m_nComebackBonusHealthCritical`, `m_iComebackBounty`,
`m_flComebackWeightScale_Trailing_1`, `m_flComebackWeightScale_Trailing_2`,
`m_flTrailingBonusFullDeficitPercent`, `m_nKothTrailingBonusGold`, `m_nKothTrailingTeam`);
their reachability in the supported map set is not measured, so "entirely" is proven only over
the convar magnitudes. The eight names are registered; a registered name that leaves the binary
fails as `comeback-field-absent` and an unregistered name inside the scanned vocabulary fails as
`comeback-field-uncovered`. A schema name outside that vocabulary is not seen by the scan. The removal is a managed plugin and not a compiled resource. Eleven magnitudes are held
at no-comeback values:
the kill-bounty multiplier and the NPC value cap at 0.00 and 1.00, the trailing-team gold tick
at 1.00 and its ratio at the engine floor 1.01, the redirect fraction at 0.00, the
secure-behind bonus at 0.00, the biased urn off, and both respawn ramps at 0.00 in normal time
and in extra time. Fifteen names keep their engine values because they are thresholds, steps
toward a held magnitude, a cadence or an allocation. `ALLOWED_UNCOVERED` names them one by one.

`classic comeback check` reads the table out of the plugin source and scans `server.dll` across
eight vocabulary families, so a new comeback convar arrives as `uncovered` and fails the check
instead of passing unseen. It also scans the schema-side names: a comeback `m_` name that is not
in `SCHEMA_SIDE` arrives as `comeback-field-uncovered`, which is the form the second blind spot
would have taken. The first table missed the deficit-tick pair because the vocabulary
did not name it, and the check stayed green over an intact income boost; the families now
include `gold_deficit`, `trailingteam` and `idol_think`, and the pinned test holds all eleven
values.

The plugin counts a target as applied only when its value after the write equals the target, and
writes the result to `nocomeback.log` at load and at startup.

**Evidence:** `docs/probes/2026-11-30-comeback-removal.md`,
`artifacts/probes/nocomeback-windows.json`, `artifacts/probes/nocomeback-debian.json`.

## D-07 — The launch path resolves the Proton the host has

**Source:** measured 2026-11-30 on the Debian host. `classic session` refused
`Exec format error` for the Windows server binary because `_proton()` found no Proton: the host
keeps GE-Proton at `/opt/ge/GE-Proton11-14-x86_64/proton`, and the resolver only knew
`/opt/proton/proton`, the Steam `ubuntu12_64` path and `which proton`.

**Consequence:** `_ge_protons()` reads `/opt/ge` or `DEADLOCK_CLASSIC_PROTON_ROOT` and orders
the candidates by version, so the newest GE-Proton is the runtime. `_launch` passes
`DOTNET_ROOT` from `DEADLOCK_CLASSIC_DOTNET_ROOT`, which the Deadworks managed host needs
before it loads any plugin. `tests/test_proton.py` checks the ordering and the root override.

**Evidence:** `docs/probes/2026-11-30-comeback-removal.md`, sections on the launch path.

## D-08 — The landing page is built by the family devkit

**Source:** owner, 2026-12-01. The page is not authored as HTML. It is rendered from
`site/landing.json` by `tools/landing.py`, which reads the Debian host through the family
cua devkit, copies popit-shell's pinned contour, controls and button assets, and runs the
full family prose registers before it writes a byte.

**Consequence:** `python -m classic.cli devkit page` probes the host over the kit's signed
TLS driver, renders the page, refuses on a prose or sweep finding, and records a ledger row.
`python tools/landing.py --check` re-renders from the stored copy without the host. The page
carries the sweep digest and row. The probe is a non-authoritative act because the Axis
ticket route answered empty from the desktop; no ticketed mutation is claimed.

**Evidence:** `site/landing.json`, `site/landing-copy.json`, `runlogs/cua-devkit/ledger.jsonl`,
`python tools/landing.py --check`.

