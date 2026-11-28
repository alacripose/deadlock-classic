# Deadlock Classic

A community rebuild of the May 2024 Deadlock sandbox for the CSDK13 thin client.

The target is four lanes, the May 2024 hero roster, the May 2024 item shop and the balance values of that build.

**Status: tooling, site and v0.1.0 tool release. Content not imported. No playable build is claimed.**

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
| CSDK13 staging and compile | built, not yet run on a real tree |
| Addon runtime | blocked on the May 2024 data and the map payload |
| CI and release workflows | built |
| Public tool release | v0.1.0 |

## The build target

Deadlock Classic rebuilds an older sandbox on the current engine tools.
It does not patch a retail install in place.
The tool stages an addon into a CSDK13 tree and installs the compiled addon into a stripped client.

The four lanes come from an owner map payload.
The hero, item and balance facts come from an owner extraction of the May 2024 build.
Both inputs stay local.
Neither input is committed or released.

## Requirements

- Windows 10 or 11 for the client path.
- Python 3.11 or newer.
- Steam and a Deadlock licence, app `1422450`.
- The reduced CSDK13 tree.
- A stripped Deadlock client tree.
- A May 2024 reference extraction.
- A four-lane payload with a manifest.

## Commands

```sh
python -m classic.cli doctor
python -m classic.cli steam plan --login ACCOUNT
python -m classic.cli catalog check catalog/catalog.json --require-content
python -m classic.cli payload check payload
python -m classic.cli stage --payload payload --catalog catalog/catalog.json --csdk CSDK_ROOT
python -m classic.cli compile --csdk CSDK_ROOT
python -m classic.cli install --strip CLIENT_ROOT --csdk CSDK_ROOT
python -m classic.cli package tool --dest dist
python -m classic.ui
```

## How a build runs

1. Find the Steam library and the Deadlock install.
2. Check the May 2024 catalog against its schema.
3. Check the four-lane payload against its manifest and hashes.
4. Stage the addon into `content/citadel_addons/deadlock_classic`.
5. Compile map and model sources with the CSDK13 resource compiler.
6. Install the compiled addon into the stripped client.
7. Package the tool and the original catalog facts.

## What a release contains

| Item | Included |
|---|---|
| Python tool and UI | yes |
| Catalog schema and checks | yes |
| Original catalog facts | yes, when supplied |
| Valve code, art, audio or maps | no |
| VPK or extracted game files | no |
| Four-lane map payload | no |

The packager refuses Valve paths, VPK files and files marked non-redistributable.

## Independence

No Primelock files are read or required.
The tool reads Steam metadata, the local reference extraction, the CSDK13 tree and this repository.
No third-party mod pack is a dependency.

## Safety

- Steam credentials are never stored.
- The SteamCMD plan leaves the password to the SteamCMD console.
- A local build reads the owner's own game files.
- The tool never writes to a retail install.

## Family guidance

Copy follows the Civilian Restore prose rules.
Run `python tools/prose_check.py` before a commit.
Source comments and docstrings are absent by rule.

## Licence

The original code and copy in this repository are MIT licensed.
No game content is licensed or included.
Deadlock is a trademark of Valve.
This project is unofficial and not affiliated with Valve.
