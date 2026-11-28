# Status

Written 2026-11-28. This file is the only status list for Deadlock Classic.

| Area | State | Evidence | Limit |
|---|---|---|---|
| Landing page | built | `site/index.html` | not served from GitHub Pages yet |
| Tool modules | built | `classic/` | unit tests only |
| Desktop UI | built | `classic/ui.py` | not opened on a Windows desktop |
| Steam lookup | built | real app manifest read on this host | no SteamCMD on PATH |
| SteamCMD plan | built | `classic/steam.py` | no download was run |
| Catalog checks | built | `classic/catalog.py` | no May 2024 data was present |
| Catalog content | missing | none | owner extraction required |
| Payload checks | built | `classic/payload.py` | no four-lane payload was present |
| Four-lane payload | missing | none | owner map content required |
| CSDK13 staging | built | `classic/csdk.py` | no CSDK13 tree found on this host |
| CSDK13 compile | built | `classic/csdk.py` | no compiler run |
| Client install | built | `classic/csdk.py` | no stripped client was written |
| Addon runtime | blocked | none | needs the data and a game-side loader |
| CI | passing | run 46154742136, four jobs | nothing beyond the test suite |
| Release | published | v0.1.0, run 46154787243 | tool archive only |
| Sites deployment | published | Pages run 46154742103 | site only |

## Host reading, 2026-11-28

Steam lists app `1422450` and the Deadlock build `26986979`.
The install holds 331 VPK entries and `steam.inf`.
No CSDK13 tree was found.
SteamCMD was not on `PATH`.
These are local readings and no paths are recorded here.

## What is claimed

The tool can find Steam, check a catalog and check a payload. It can stage an addon, invoke the CSDK13 compiler and install into a stripped client.
Those paths have unit coverage.
They have not been exercised against a real CSDK13 tree, a real client or a real May 2024 extraction.

## What is not claimed

No playable four-lane build exists in this repository.
No May 2024 hero, item or balance data has been imported.
No addon has been compiled or mounted.
No addon release has been published.
No screenshot or client witness exists.
