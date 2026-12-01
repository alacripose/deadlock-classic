# TICKET-0002 — civilian bots hosted on the Debian system

## Requirement

Owner, 2026-11-29. The Deadlock Classic bots are civilian residents, not Valve bots. Their
clients run on the Debian system. The player reaches them through dual signed matchmaking
over Cloudflare tunnels. A player can return to a resident and continue with it.

## Acceptance

| Item | Condition |
|---|---|
| A1 | A bot is never started on the player machine by default |
| A2 | The player machine refuses with a named code and a next command |
| A3 | A match is one manifest with a BLAKE3 identity over the signed fields |
| A4 | Both `popit-publisher` and `restore-stream` sign the same bytes |
| A5 | One signature, a shared key, a tampered manifest and an expired manifest are each refused by name |
| A6 | A host verifies a manifest before it accepts a resident slot |
| A7 | Each resident owns a state directory that survives a process restart |
| A8 | The host reports each missing piece, `host-not-linux`, `xvfb-absent`, `runtime-absent`, `client-absent`, `tunnel-absent` |
| A9 | The client launch reads its argument list and its environment from the SDK launcher file |
| A10 | A bot fleet serves a Popit page and a probe reads that page over loopback |

## Evidence

| Item | State |
|---|---|
| A1 to A5, A7 to A10 | built and covered by tests |
| A6 | built for the assignment path, no host intake server yet |
| Debian host run | not run |
| Tunnel run | not run |
| Played match | not run |

## Limits

The match endpoint on the Debian host is not implemented in this pass. No client ran under
Xvfb, no tunnel was opened and no resident played a match.
