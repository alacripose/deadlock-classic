# 2026-11-29 live tunnel session and civilian store

## What was asked

Owner, 2026-11-29. The client had to connect through the Cloudflare tunnel to the
scratch matchmade server, stay connected past the three-minute timeout, and enter
a match with the seeded `civ01` resident. The resident's private store had to
show localization-derived self facts and at least one player conversation entry.
The work had to stay on `fix/engine-managed-vpk-name` and use the repository
probes and probe records.

## What changed

| File | Change |
|---|---|
| `classic/session.py` | connection waits use a launch timestamp and accept a fresh `S2C_CONNECTION` line instead of a stale one; `join` and `connect` pass the launch time |
| `probes/live_join.py` | `--hold N` and `--hold -1` keep the relay process and client alive after a successful join |
| `probes/server_console.py` | read-only netcon capture probe that keeps the dedicated server console attached and records connection receipts |
| `classic/vpk.py` | default install name is the engine-managed `pak03` |
| `classic/cli.py` | `install-vpk --name` defaults to `pak03` |
| `tests/test_vpk.py` | install target is `pak03_dir.vpk` |
| `classic/data.py` | migration preserves the 2024 tracked-projectile class and a recorded 2024 item tier |
| `payload/panorama/scripts/classic_tooltip.js` | header pass runs for the fixture ability and the optional upgrade probe is guarded |
| `tests/test_bots.py` | the probe test uses an ephemeral loopback port instead of the live relay port |
| `docs/CSDK13.md` | engine-managed install path and command |
| `README.md` | installed name, size and digest |
| `docs/STATUS.md` | installed name, size and digest |
| `docs/PAYLOAD.md` | install command names the engine slot |

The VPK content was already correct. The engine mounts the addon from the
engine-managed `pak03_dir.vpk`; the legacy `deadlock_classic_dir.vpk` is absent.
The installed file is 4,956,335 bytes with SHA-256
`7d020c2c8837e07be2a09c09774e3aa3c4d27e847defc0d425c701c48c3c44ea`, matching
`dist/deadlock_classic_dir.vpk`.

## What was measured

| Run | Result |
|---|---|
| `python -m unittest discover -q` | 130 tests, 0 failed, 17 skipped |
| `python -m unittest tests.test_tooltip_js tests.test_vpk tests.test_civilian -q` | 24 tests, 0 failed |
| `python probes/vpk_engine_name.py --game <client> --dist dist/deadlock_classic_dir.vpk` | `ok: true` |
| `python probes/server_console.py --port 27118 --seconds 240 ...` | `ok: true`, 853,490 bytes, `ClientPutInServer create new player controller [rat burger]` |
| `python probes/live_join.py ... --hold -1` | `ok: true`, fresh `first_connection_line` at launch, client pid `10300` |
| `python tools/prose_check.py` | 0 findings |

The live run used server port 27115, host tunnel
`https://budget-fancy-ringtones-win.trycloudflare.com`, game tunnel
`https://raises-liz-donations-composite.trycloudflare.com`, client relay
`127.0.0.1:27116`, session `scratch-match-0005` and map `dl_midtown`.

### Client and server receipts

| Reading | Value |
|---|---|
| launch time | `11/28 23:32:43` command line, second run `11/28 23:38` |
| fresh connection line | `11/28 23:38:32 [SignonState] CL:  CNetworkGameClient::OnSwitchLoopModeFinished( remoteconnect : success )` |
| client receive | `11/28 23:38:33 [Client] Received S2C_CONNECTION from 127.0.0.1:27116 [addons:'']` |
| client connect | `11/28 23:38:33 [Client] CL:  Connected to '127.0.0.1:27116'` |
| client game | `11/28 23:38:54 [SignonState] CL:  CNetworkGameClient::OnSwitchLoopModeFinished( game : success )` |
| client pid | `10300` |
| server console | `Sending S2C_CONNECTION to 127.0.0.1:48268 [addons:'']` |
| server player receipt | `ClientPutInServer create new player controller [rat burger]` |
| server signon | `Client 0 'rat burger' signon state SIGNONSTATE_CONNECTED -> ... -> SIGNONSTATE_FULL` |
| host receipt | `session.joined` at `2026-11-29T06:38:33Z`, `client_pid: 10300`, `connected: true` |
| timeout check | `NETWORK_DISCONNECT_TIMEDOUT` count `0`; client alive at `23:42:12`, more than three minutes after connect |
| relay | held open by `probes/live_join.py --hold -1`; the process and client remained alive |

The engine does not emit a literal server line `Client: Connected` in this build.
The matching server-side receipt is the `Sending S2C_CONNECTION` and
`ClientPutInServer create new player controller [rat burger]` pair, followed by
the signon transitions to `SIGNONSTATE_FULL`. The client-side `CL: Connected to`
line is recorded in the client console. Both receipts name the same live client.

### Civilian store

`python3 probes/civilian_match.py --session ... --resident civ01 --root
/var/lib/deadlock-classic` returned `ok: true` against the live session.

| Check | Value |
|---|---|
| resident | `civ01` |
| hero | `viscous` |
| match | `match-0005` |
| resident in session | true |
| store present | true |
| records | 3,278 |
| facts | 3,271 |
| localization facts | 3,271 |
| localization files | 11 |
| seeded facts | 3,259 |
| player chat rows | 3 |
| chat speakers | `bot:alpha`, `player` |
| store digest | `blake3:cef3fe25dc217c8963f85cead5ef4f069d1bf7275abb061cff82a72fcb3dbce6` |

The inspected player row includes `Hello civ01, I am alacriprime.` from the
player conversation. The localization rows include the hero's own facts,
including `Goo Cannon`, `An Alternate weapon form` and `Goo Mastery`.

## Evidence

| Artefact | Path |
|---|---|
| client connector result | `artifacts/session-live-receipt/hold-pass.log` |
| connection receipt log | `artifacts/session-live-receipt/connection-pass.jsonl` |
| client console snapshot | `artifacts/session-live-receipt/client-console-pass.log` |
| host receipts | `artifacts/session-live-receipt/receipts-pass.jsonl` |
| server console capture | `artifacts/session-live-receipt/server-console.txt` |
| server capture result | `artifacts/session-live-receipt/server-console-run.log` |
| civilian proof | `artifacts/session-live-receipt/civilian-match.json` |
| prior passing civilian proof | `artifacts/session-live-final/civilian-match-pass.json` |

## What is not measured

The full pre-commit hook passed under the project virtualenv with 130 tests and
zero prose findings. The system `python` on this host does not have the project
`websockets` dependency, so the hook must run with `.venv/Scripts` first on
`PATH`. That is the project environment, not a hook bypass.

The server console contains repeated `CTextConsoleWin::GetLine` noise from the
dedicated Wine console. The connection and signon lines were extracted from the
same capture.

The engine server does not print the literal string `Client: Connected`; the
captured server receipt is the `ClientPutInServer` line above. The player
conversation rows in the store are from the existing player conversations and
were re-inspected on this live session; no new chat was sent during this run.
