# Four-lane payload

The payload carries the owner map content for the four-lane layout.
It is a folder with `manifest.json` at its root.
Every listed file sits beside the manifest or below it.

## Manifest

```json
{
  "schema": "deadlock-classic.payload/1",
  "addon": "deadlock_classic",
  "version": "0.1.0",
  "notes": "Four-lane map content",
  "files": [
    {
      "path": "maps/citadel_classic.vmap",
      "bytes": 1234,
      "sha256": "0000000000000000000000000000000000000000000000000000000000000000",
      "redistributable": true
    }
  ]
}
```

Paths are POSIX relative paths.
Absolute paths, drive letters, `..` segments, backslashes, symlinks, VPK files and `game/` paths are refused.

`redistributable` must be true for a file to enter an addon package.
Set it only for work the owner may publish.

## Checks

```sh
python -m classic.cli payload check payload
```

The check compares byte size and SHA-256 for every file.
It names the first fault and refuses the payload.

## Stage and build

```sh
python -m classic.cli stage --payload payload --catalog catalog/catalog.json --csdk CSDK_ROOT
python -m classic.cli compile --csdk CSDK_ROOT
python -m classic.cli install --strip CLIENT_ROOT --csdk CSDK_ROOT
python -m classic.cli package vpk --input CSDK_ROOT/game/citadel_addons/deadlock_classic --dest dist
python -m classic.cli install-vpk --vpk dist/deadlock_classic_dir.vpk --game CLIENT_ROOT --name pak03
```

Staging writes to `content/citadel_addons/deadlock_classic`.
Compile reads supported sources there and writes compiled files to `game/citadel_addons/deadlock_classic`.
Install copies both trees into the stripped client.
The VPK command packs the compiled tree with Source2Viewer.

## What the payload must contain

The map source, its entities and the lane data for the May 2024 layout.
The exact file set is owned by the map author.
This repository does not invent it and does not ship a substitute.

## Current preview

The present payload holds five original Panorama sources and one original English localization file.
The localization file uses the mod's own tokens. It does not copy Valve text.
The map and item-cost content remain absent.
Hero and ability VData are a separate local data build.
The local data VPK carries the compiled scripts and the 215-byte custom localization resource.
The VPK holds 13 entries. Five come from the payload sources. One is a Valve text file. Seven come from the local data build.
It is installed as a local test, not a release.

## What a clone can build

A clone builds the source package, not the VPK.
The source package holds the six files and their digests.
The VPK needs a Valve text file and a local data build, so only its digest is recorded.

`payload check` is the reproduction step. It reads `manifest.json` and compares the byte count and SHA-256 of every file it names.
`payload verify` adds the part a clone can fail. Every named file must be tracked by git. The pack inventory must add up.
The VPK is a record, not a build product of this repository. Its digest is written down and checked when the file is present.

## Missing piece

No four-lane payload is present.
The stage and compile paths have run on the preview only.
