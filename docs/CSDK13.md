# CSDK13 contract

The tool follows the family client and forge evidence on disk.

## Inputs

- `CSDK13_ROOT`, or `--csdk`, points at the reduced CSDK13 tree.
- The tree must hold `game/bin/win64/resourcecompiler.exe` and `game/citadel/gameinfo.gi`.
- The stripped client root must hold `game/bin/win64/deadlock.exe`.

## Compile

The compiler accepts `.vmap`, `.vmdl`, `.vdata`, `.xml`, `.js` and `.css` sources.
It runs from `<csdk>/content`.
The command is:

```text
<csdk>/game/bin/win64/resourcecompiler.exe -nop4 -f -game <csdk>/game/citadel -i citadel_addons/<addon>/<source>
```

The source path is relative to the content root.
Compiled output lands in `<csdk>/game/citadel_addons/<addon>`.
The compiled suffix is `_c`.

## Install

The client mounts compiled addons from `game/citadel_addons/<addon>`.
It reads editable content from `content/citadel_addons/<addon>`.
Install copies both trees into the stripped client.

## VPK

The release addon is a VPK built by the Source2Viewer CLI.
The command packs the compiled tree with `--vpk_create`.
The engine-managed installed file is `game/citadel/addons/pak03_dir.vpk`.
The addon source name is `deadlock_classic`, not the mounted filename.

```sh
python -m classic.cli package vpk --input <csdk>/game/citadel_addons/<addon> --dest dist
python -m classic.cli install-vpk --vpk dist/deadlock_classic_dir.vpk --game <client> --name pak03
```

The VPK writer is the family Source2Viewer tool, not a repository implementation.

## Why the CSDK is the compiler host

The resource compiler loads game modules and base content from the tree it owns.
Pointing it at a stripped root fails to load `modtools`.
The CSDK compiles and the strip runs.

## Refusals

| Code | Meaning |
|---|---|
| `csdk-absent` | No compiler and gameinfo under the given root |
| `csdk-gameinfo-absent` | Compiler found, gameinfo missing |
| `strip-absent` | No client binary under the strip root |
| `addon-absent` | No staged addon to compile |
| `compile-failed` | The compiler returned non-zero |
| `compile-empty` | The compiler returned zero but wrote no `_c` file |
| `vpk-tool-absent` | No Source2Viewer CLI was found |
| `vpk-create-failed` | Source2Viewer returned non-zero |
| `vpk-target-exists` | An installed VPK is already present |

## Observed build

CSDK13 build 6836 compiled two VData sources to `_c` files.
The 4,956,335-byte VPK was installed as `pak03_dir.vpk` with SHA-256 `7d020c2c8837e07be2a09c09774e3aa3c4d27e847defc0d425c701c48c3c44ea`.
It carries the current compiled addon.
The current process has a responsive `Deadlock` window.
A fresh data-load log for the corrected roster has not been captured.
No gameplay was measured.
