# 2026-11-29 headless civilian bots

## What was asked

Owner, 2026-11-29. The bots belong to the Deadlock Classic repo and the Popit Shell issue 1
work, and they are civilian bots in Deadlock instead of Valve bots. They must run headlessly.
Their clients run on the Debian system, as part of the dual signed matchmaking over
Cloudflare tunnels. The point is persistent civilian heroes a player can return to.

## What was built

| File | Purpose |
|---|---|
| `classic/signing.py` | Ed25519 over `openssl`, canonical JSON, BLAKE3 identity, trust file |
| `classic/match.py` | `deadlock-classic.match/1`, dual signature, window, named refusals |
| `classic/botfleet.py` | Debian host report, per resident assignment, Xvfb and wine launch |
| `classic/bots.py` | player side request over the tunnel, fleet report, Popit page and probe |
| `classic/cli.py` | `match` and `bots` command groups |
| `tests/test_match.py` | 18 tests for the contract, the assignment and the host gate |

## What was measured

| Run | Result |
|---|---|
| `pytest tests/test_match.py tests/test_bots.py` | 27 passed |
| `pytest tests` | 97 passed, 5 failed, 17 skipped |
| `match keygen`, `match trust`, `match build` | two keys, one trust file, one manifest |
| `match sign` twice, `match verify` | both signatures verify, identity `blake3:183a4e01f2c168da` |
| `bots host --client <client>` | four refusals: `host-not-linux`, `xvfb-absent`, `runtime-absent`, `tunnel-absent` |
| `bots assign --root artifacts/bots-host` | two slots, two resident directories, distinct ports |
| `bots up` with the default host | refused `bot-host-player-machine` |

The five failing tests are `tests/test_tooltip_js.py`. That file, `tests/tooltip_harness.js`
and `classic/panorama.py` are untracked work that was present before this pass. `git
status` lists them as untracked, and no bot file imports them.

## What an earlier local test showed

A local client launch was attempted before the host split, on this Windows machine, with
the SDK launcher arguments and no `VPROJECT`.

| Reading | Value |
|---|---|
| Process | `deadlock.exe` pid 21684, a window at `-32000,-32000` |
| Window moved offscreen | `SetWindowPos` returned true |
| Survivor after eight seconds | no, the process exited |
| `console.log` | absent |

That run is why the launcher environment is read from the `.bat` and why an exit inside the
settle window is recorded as `bot.exited`, not as ready. It also shows that a hidden window
on the player machine is not the target. The Debian host is.

## What is not measured

No bot client ran on the Debian system. No tunnel was opened. No resident played a match.
Those need a host run with its own receipt, and this record does not claim them.
