# Deadlock Classic

A community rebuild of the May 2024 Deadlock sandbox for the CSDK13 thin client.

The target is four lanes, the May 2024 hero roster, the May 2024 item shop and the balance values of that build.

**Status: tooling and a local 2024 hero and ability data VPK with its own English localization. The current build is installed in the local game and its window is responsive. A fresh data-load log has not been captured. The four-lane map, item costs and a gameplay witness are not present.**

Site: https://alacripose.github.io/deadlock-classic/
Release: https://github.com/alacripose/deadlock-classic/releases/tag/v0.1.0

## What is here

| Part | State |
|---|---|
| Landing page | built |
| Python tool and desktop UI | built |
| Steam discovery and install plan | built |
| Catalog schema and checks | built |
| Four-lane payload checks | built |
| Data migration | run on the May 2024 build VPK; 36 shared heroes and 437 shared abilities |
| Custom localization | one original English resource staged into the local VPK |
| CSDK13 staging and compile | run on CSDK13 build 6836; two VData sources compiled |
| Addon VPK | 4,956,335 bytes; installed as `pak03_dir.vpk` in the local game |
| Addon runtime | current window responsive; fresh data-load log not captured; no gameplay witness |
| CI and release workflows | built |
| Public tool release | v0.1.0 |
| Civilian bot contract | built |
| Civilian bot host | Debian only, not run yet |

## Civilian bots

The bots are civilian residents, not Valve bot actors. Their clients run on the Debian
system, inside a virtual display, as part of the dual signed matchmaking that reaches the
player over a Cloudflare tunnel.

Each resident keeps one identity and one state directory across matches. A player can
return to a resident that already played.

The player machine never hosts a bot. `bots up` with the default host is refused as
`bot-host-player-machine`, and the player machine sends a signed match request instead.

```sh
python -m classic.cli match verify --manifest match.json --trust trust.json
python -m classic.cli bots request --origin https://bots.example --manifest match.json --trust trust.json
```

See [docs/BOTS.md](docs/BOTS.md) for the manifest, the two signers, the host slots and the
refusals.

## The build target

Deadlock Classic rebuilds an older sandbox on the current engine tools.
It does not patch a retail install in place.
The tool stages an addon into a CSDK13 tree and installs the compiled addon into a stripped client.

The four lanes come from an owner map payload.
The hero, item and balance facts come from the May 2024 build's own `game/citadel/pak01_dir.vpk`.
Both inputs stay local.
Neither input is committed or released.
The content-addon file from another project is not a reference source.

## Requirements

- Windows 10 or 11 for the client path.
- Python 3.11 or newer.
- Steam and a Deadlock licence, app `1422450`.
- The reduced CSDK13 tree.
- A stripped Deadlock client tree.
- The May 2024 build's own `game/citadel/pak01_dir.vpk`.
- The `keyvalues3` package for data migration.
- A four-lane payload with a manifest.

## Commands

```sh
python -m classic.cli doctor
python -m classic.cli steam plan --login ACCOUNT
python -m classic.cli catalog check catalog/catalog.json --require-content
python -m classic.cli payload check payload
python -m classic.cli data migrate --kind heroes --template CURRENT.vdata --reference MAY_2024.vdata --out OUT.vdata
python -m classic.cli data migrate --kind abilities --template CURRENT.vdata --reference MAY_2024.vdata --out OUT.vdata
python -m classic.cli data localization --reference payload/resource/localization --csdk CSDK_ROOT
python -m classic.cli stage --payload payload --catalog catalog/catalog.json --csdk CSDK_ROOT
python -m classic.cli compile --csdk CSDK_ROOT
python -m classic.cli install --strip CLIENT_ROOT --csdk CSDK_ROOT
python -m classic.cli package tool --dest dist
python -m classic.cli package vpk --input CSDK_ROOT/game/citadel_addons/deadlock_classic --dest dist
python -m classic.cli install-vpk --vpk dist/deadlock_classic_dir.vpk --game CLIENT_ROOT --name pak03
python -m classic.ui
```

## Data-only local path

The data command merges numeric 2024 values into a current VData template.
It matches heroes by `m_HeroID` and abilities by top-level key.
It removes the 66 ability `_include` paths because the current VPK already holds the merged entries.
It raises current-only gold levels until every hero gold sequence is strictly increasing.
It copies the 2024 `m_bDisabled` state for shared heroes and disables every current hero absent from 2024.
The result keeps 24 heroes available, disables 43, and leaves `hero_base` alone.
The localization command stages only original English tokens from `payload/resource/localization` and does not copy stock game text.

```sh
python -m pip install -r requirements.txt
python -m classic.cli data migrate --kind heroes --template CURRENT.vdata --reference MAY_2024.vdata --out OUT.vdata
python -m classic.cli data migrate --kind abilities --template CURRENT.vdata --reference MAY_2024.vdata --out OUT.vdata
python -m classic.cli data localization --reference payload/resource/localization --csdk CSDK_ROOT
python -m classic.cli compile --csdk CSDK_ROOT --addon deadlock_classic
python -m classic.cli package vpk --input CSDK_ROOT/game/citadel_addons/deadlock_classic --dest dist --replace
```

The current build is installed as `pak03_dir.vpk` with SHA-256 `7d020c2c8837e07be2a09c09774e3aa3c4d27e847defc0d425c701c48c3c44ea`.
The four-lane map and item cost migration remain absent.

## How a build runs

1. Find the Steam library and the Deadlock install.
2. Check the May 2024 catalog against its schema.
3. Check the four-lane payload against its manifest and hashes.
4. Stage the addon into `content/citadel_addons/deadlock_classic`.
5. Compile map and model sources with the CSDK13 resource compiler.
6. Install the compiled addon into the stripped client.
7. Package the tool and, when compiled content exists, the addon VPK.

## What a release contains

| Item | Included |
|---|---|
| Python tool and UI | yes |
| Catalog schema and checks | yes |
| Original catalog facts | yes, when supplied |
| Public tool archive | yes |
| Local data addon VPK | local owner build only |
| Valve code, art, audio or maps | no |
| Extracted game files or Valve VPK content | no |
| Four-lane map payload | no |

The packager refuses Valve paths, VPK files and files marked non-redistributable.

## Release gate

The Debian dual-signed Ed25519 package flow, the Cloudflare tunnel delivery and the tool's one-click launcher must each be verified under the family convention. Until then, no addon VPK is published.
The installed `pak03_dir.vpk` is a local test build, not a release.

## Independence

No Primelock files are read or required.
The tool reads Steam metadata, the May 2024 build's own VPK, the CSDK13 tree and this repository.
No third-party mod pack is a dependency.

## Safety

- Steam credentials are never stored.
- The SteamCMD plan leaves the password to the SteamCMD console.
- A local build reads the owner's own game files.
- The tool writes only a new addon VPK under the game addon folder. It does not patch game files.

## Family guidance

Copy follows the Civilian Restore prose rules.
Run `python tools/prose_check.py` before a commit.
Source comments and docstrings are absent by rule.

## Licence

The original code and copy in this repository are MIT licensed.
No game content is licensed or included.
Deadlock is a trademark of Valve.
This project is unofficial and not affiliated with Valve.
