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
