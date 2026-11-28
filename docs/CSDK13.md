# CSDK13 contract

The tool follows the family client and forge evidence on disk.

## Inputs

- `CSDK13_ROOT`, or `--csdk`, points at the reduced CSDK13 tree.
- The tree must hold `game/bin/win64/resourcecompiler.exe` and `game/citadel/gameinfo.gi`.
- The stripped client root must hold `game/bin/win64/deadlock.exe`.

## Compile

The compiler runs from `<csdk>/content`.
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

## Not claimed

No CSDK13 tree was present for this build.
The command shape comes from the client source on disk, not from a compiler run in this repository.
