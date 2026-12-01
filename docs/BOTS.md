# Civilian bots

A civilian bot is a resident player in Deadlock Classic. It is not a Valve bot actor.
Its client runs on the Debian system, and the player reaches it through matchmaking.

The resident keeps one identity and one state directory across matches. A player can
return to a resident that has already played, and that resident continues from where it
stopped.

## Host split

| Host | Runs | Never runs |
|---|---|---|
| Player machine (Windows) | the Classic tool, the client, the signing commands | bot clients |
| Debian system | bot clients under a virtual display, resident state, the match endpoint | the player's own client |

`python -m classic.cli bots up` with the default host is refused as
`bot-host-player-machine`. The player machine sends a signed match request instead.
A local client is a development rig only and needs `--host local-dev --allow-local-dev`.

## Match manifest

The manifest is `deadlock-classic.match/1`. Its identity is a BLAKE3 digest over the
signed fields, and the player and the host both read that same digest.

| Signed field | Content |
|---|---|
| `match_id` | one match |
| `addon` | the Classic addon name and identity |
| `host` | the Debian endpoint the bots join through |
| `residents` | resident id, hero, body id, persistence flag |
| `player` | the player account the match is for |
| `issued_at`, `expires_at` | a one hour window |
| `nonce` | a single use value |

Two signers sign the same bytes. The two roles hold two different keys.

| Signer | Role |
|---|---|
| `popit-publisher` | the Windows client and package trust path |
| `restore-stream` | the Debian Restore stream trust path |

A manifest that carries one signature is refused `signature-absent`. A manifest whose two
signatures come from one key is refused `signature-not-dual`. A manifest whose bytes
changed after signing is refused `match-identity`. The keys are Ed25519 PEM keys and the
operations run through `openssl`, which is the family convention the shell uses.

## Bot host

The bot host is the Debian system. Each slot gets a virtual display, a console port and a
state directory.

| Item | Value |
|---|---|
| Display | `xvfb-run -a -n <99+index> -s "-screen 0 640x360x24"` |
| Runtime | `wine` on the reduced CSDK13 client |
| Console | `-netconport <28001+index>` for commands and the boot log |
| State | `/var/lib/deadlock-classic/residents/<resident_id>` |
| Client args | the launch contract read from the SDK `.bat`, plus headless flags |

The launch contract is read from `deadlock with Tools.bat`. That file also carries
`set VPROJECT=1`, and the launcher passes those values as the client environment. A launch
that drops them is a different launch, which the host records.

The host reports each missing piece by name before it starts anything.

| Refusal | Meaning |
|---|---|
| `host-not-linux` | this machine is not the bot host |
| `xvfb-absent` | no virtual display |
| `runtime-absent` | no wine for the Windows client |
| `client-absent` | no client binary |
| `tunnel-absent` | no `cloudflared` for matchmaking |
| `bot-host-player-machine` | a bot was requested on the player machine |
| `local-dev-not-authorized` | a local client without the development flag |
| `match-unverified` | an assignment from a manifest that was not verified |

## Tunnel

Matchmaking reaches the host over a Cloudflare tunnel. `bots request --origin <tunnel>`
verifies the manifest against the trust file before it sends one byte. The request is
refused `tunnel-origin-insecure` unless the origin is `https` or loopback.

## Commands

```sh
python -m classic.cli match keygen --private publisher.key --public publisher.pem
python -m classic.cli match trust --out trust.json --signer popit-publisher=publisher.pem --signer restore-stream=stream.pem
python -m classic.cli match build --id match-0001 --addon deadlock_classic --origin https://bots.example --resident "id=civ01,hero=haze,body=debian-wine" --player ACCOUNT --out match.json
python -m classic.cli match sign --manifest match.json --signer popit-publisher --key publisher.key --public publisher.pem
python -m classic.cli match sign --manifest match.json --signer restore-stream --key stream.key --public stream.pem
python -m classic.cli match verify --manifest match.json --trust trust.json
python -m classic.cli bots request --origin https://bots.example --manifest match.json --trust trust.json
python -m classic.cli bots host --client CLIENT
python -m classic.cli bots assign --manifest match.json --trust trust.json --client CLIENT --root /var/lib/deadlock-classic
python -m classic.cli bots report
python -m classic.cli bots serve --port 8797
python -m classic.cli bots probe --port 8797
```

## Where this meets the Popit Shell issue 1 work

The issue sets the governed development path for family projects. The bot host answers four
of its clauses, and each answer is a named check rather than a claim.

| Clause | Answer here |
|---|---|
| A74, one real cross layer slice | a verified manifest reaches a Debian host and becomes one resident slot |
| A75, runtime and role compatibility | the resident is a Python contract, the body is a Windows client under wine |
| A76, evidence derived state | assigned, materialised and launched are separate readings |
| A57 to A60, no reduced authority | both signers are required on the same bytes, and neither key is interchangeable |

## What is measured, and what is not

| Reading | State | Evidence |
|---|---|---|
| Manifest build, dual sign, verify | measured | unit tests and an `openssl` round trip on this host |
| Tamper, single signature, shared key, expiry | measured | each refusal is a unit test |
| Assignment and resident state | measured | `bots assign` wrote two resident directories |
| Host report | measured | `bots host` on this host names four gaps |
| Player machine gate | measured | `bots up` refused `bot-host-player-machine` |
| Bot client on Debian | not run | no Debian host was reached in this pass |
| Tunnel delivery | not run | no tunnel was opened in this pass |
| A played match | not run | no resident played a match in this pass |

The repository does not claim a running bot on the Debian system until a host run is
recorded with its own receipt.
