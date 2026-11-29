# Deadlock Classic project rules

## Scope

This repository owns the Deadlock Classic tool, catalog format, landing page and release workflow.
It does not own the CSDK13 tree, the stripped client or the owner reference extraction.

## Content boundary

- No Valve code, art, audio, map, VPK or extracted game file enters this repository.
- Reference extractions stay untracked and local.
- A release carries the tool and original catalog facts.
- The packager refusal is not bypassed or weakened.

## Source rules

- No comments or docstrings are authored in this repository.
- No credentials, tokens, private data or local absolute paths are committed.
- Copy follows the family prose rules and `tools/prose_check.py`.

## Work

- Tests run before a commit through `.githooks/pre-commit`.
- Every claim names its evidence.
- A build that was not run is not reported as passing.
- The thin client and CSDK13 tree are external inputs, never vendored copies.

## Civilian bots belong to the Debian host

**Owner instruction, 2026-11-29:** *"the bots are supposed to have their clients ran on the
debian system not the players main computer they're part of the custom dual signed
matchmaking over cloudflare tunnels we'll use for deadlock classic. this is so we can have
persistent civilian heroes that the player can go back to and continue fighting and
improving"*.

- **Host.** Bot clients run on the Debian system under a virtual display. The player
  machine builds the tool and the player's own client. It never hosts a bot.
- **Gate.** `python -m classic.cli bots up` with the default host is refused
  `bot-host-player-machine`. A local client is a development rig behind
  `--host local-dev --allow-local-dev`, and it is not a bot host.
- **Trust.** A match is a `deadlock-classic.match/1` manifest signed by both
  `popit-publisher` and `restore-stream`. One signature is `signature-absent`, one key used
  twice is `signature-not-dual`, and a manifest that changed after signing is
  `match-identity`. No manifest reaches a host before it verifies against a trust file.
- **Continuity.** A resident is a directory under
  `/var/lib/deadlock-classic/residents/<resident_id>`, written before its client starts.
  Replacing a process does not replace the resident.
- **Evidence.** A Debian host run, a tunnel and a played match each need their own receipt.
  This repository claims none of them until one is recorded.

## Family project audit

**family-project-audit:begin**
**Block schema:** `civilian-restore.family-project-agents/2`.
**Canonical record:** `civilian-restore/docs/FAMILY-PROJECT-AUDIT.md` digest `blake3:88026d8c5051`.
**Roster:** 55 extracted projects and 10 archive-only projects across the drives named in the canonical record.
**Folder boundary:** non-authoritative, recorded 2026-11-26 and 2026-11-29.
**CSDK lineage:** family CSDK 10, 11, 12 and 13 checkouts are family-owned. They are not the official CSDK.
**Permanent fixture:** The `secure_shell` game store is a permanent family fixture, not a per-project dependency. On the Debian host, `secure-shell-game-store.service` is enabled and active. It restarts on stop, admits game documents only under a `game-admit` Axis ticket and read receipt, and writes a receipted heartbeat every 15 seconds. Its live state is exported to `secure_shell_v2/reports/game-store-status.json`. The heartbeat is operational, not a game measurement. A project never builds a private substitute store and is never blocked by missing Mongo. If its own host cannot reach the fixture, it records `store-fixture-unreached` with the next host command and continues with its non-store work.
**Primelock:** separate lineage. Its addons are staged under `Project8Staging/Reduced_CSDK_10/content/citadel_addons`.
The addon folders are `primelock_3lane`, `primelock_assets`, `primelock_openlock` and `openlock_primelock_em1_soldier`.
That staging tree is not the official CSDK.

**Archived family source:** 33 archives, including `ala-system`, `citadel_lua`, `dota-0423lite`, `portal_rust`, `alacripose-landing`, `AWA3D`. See the canonical record for all paths.

| Project | Root | Revision | Code | Probes | Packages | Signing | AGENTS |
|---|---|---|---|---|---|---|---|
| `agent_god_build` | `<drive-F>/agent_god_build` | `none` | none | 0 | none | none | yes |
| `civ_target` | `<drive-F>/civ_target` | `none` | none | 0 | none | none | yes |
| `ala-system` | `<drive-F>/Documents/ala-system` | `2e72b3405d0e dirty` | js:30, sh:1 | 0 | package.json | sha256 | yes |
| `alacripose-landing` | `<drive-F>/Documents/alacripose-landing` | `624ef231eb03` | py:14, mjs:5 | 3 | package.json | sha256 | yes |
| `AWA3D` | `<drive-F>/Documents/AWA3D` | `c915fbe5869b dirty` | rs:42, py:22, js:9, mjs:4, ps1:2 | 1 | none | sha-256, sha256 | yes |
| `brass-meridian` | `<drive-F>/Documents/brass-meridian` | `9c221e3dc544` | mjs:14, ts:11, py:2, rs:1 | 1 | package.json, dist:4 | ed25519, gpg, sha256 | yes |
| `bspt` | `<drive-F>/Documents/bspt` | `none` | none | 0 | none | none | yes |
| `civilian-restore` | `<drive-F>/Documents/civilian-restore` | `none dirty` | py:14, cs:1 | 2 | none | blake3, cosign, ed25519, gpg, sha-256, sha256, signify | yes |
| `deadlock-classic` | `<drive-F>/Documents/deadlock-classic` | `c1e1a9229c59 dirty` | py:34, js:4, cs:1, sh:1 | 0 | none, dist:2 | ed25519, sha-256, sha256 | yes |
| `income-engine` | `<drive-F>/Documents/income-engine` | `none` | py:7, js:1, mjs:1 | 0 | none | sha256 | yes |
| `laya-cua-agent` | `<drive-F>/Documents/laya-cua-agent` | `none` | py:31, sh:7 | 0 | pyproject.toml | gpg, sha256 | yes |
| `mako-ios6` | `<drive-F>/Documents/mako-ios6` | `68af4d0808a1` | h:1504, c:1116, cpp:130, sh:23, py:5, js:1 | 1 | none | blake3, ed25519, sha-256, sha256 | yes |
| `mc3-client13` | `<drive-F>/Documents/mc3-client13` | `4c01b774594b dirty` | py:7 | 0 | none | ed25519, sha256 | yes |
| `minidoc` | `<drive-F>/Documents/minidoc` | `none` | none | 0 | none | none | yes |
| `popit-blender` | `<drive-F>/Documents/popit-blender` | `5a84736d2123 dirty` | py:45, js:2, sh:1 | 26 | none, dist:2 | sha256 | yes |
| `popit-shell` | `<drive-F>/Documents/popit-shell` | `d02acf3466db` | py:41, js:19, mjs:2, ps1:2 | 22 | none | blake3, ed25519, sha-256, sha256 | yes |
| `portal-shell` | `<drive-F>/Documents/portal-shell` | `5d16b1376ed1 dirty` | go:76, py:8, sh:1 | 1 | go.mod | blake3, sha-256, sha256 | yes |
| `stripe` | `<drive-F>/Documents/stripe` | `none` | js:1 | 0 | package.json | none | yes |
| `wayfinder-hand` | `<drive-F>/Documents/wayfinder-hand` | `none` | java:12 | 0 | build.gradle | none | yes |
| `Reduced_CSDK_10_F` | `<drive-F>/Downloaded Files/Reduced CSDK 10` | `none` | none | 728 | none | none | yes |
| `goose-work` | `<drive-F>/goose-work` | `none` | none | 0 | none | none | yes |
| `gpui-probe` | `<drive-F>/gpui-probe` | `none` | rs:1 | 0 | Cargo.toml | none | yes |
| `mods` | `<drive-F>/mods` | `none` | none | 0 | none | none | yes |
| `planet-shploingus` | `<drive-F>/planet-shploingus` | `115fdf743b24 dirty` | rs:91, cpp:1, sh:1 | 0 | Cargo.toml | sha-256, sha256 | yes |
| `shploingus` | `<drive-F>/shploingus` | `1f47a7adc01b dirty` | rs:258, py:51, ps1:2 | 4 | Cargo.toml | sha-256, sha256 | yes |
| `shploingus-game` | `<drive-F>/shploingus-game` | `c5f78d6dfa69 dirty` | rs:84, py:16, mjs:5, sh:1 | 3 | Cargo.toml | blake3, sha-256, sha256 | yes |
| `shploingus-mod-sources` | `<drive-F>/shploingus-mod-sources` | `none` | java:1164, glsl:2, sh:1 | 0 | none | none | yes |
| `agent_god_files` | `<home>/Documents/agent_god_files` | `none` | rs:42, go:28, sh:14, py:10, ps1:4 | 3 | none | blake3, sha256 | yes |
| `ala_civ_bots_prototype` | `<home>/Documents/ala_civ_bots_prototype` | `897dcda05aa6 dirty` | java:194, mjs:18, py:12, sh:8, js:1 | 7 | build.gradle | ed25519, sha-256, sha256 | yes |
| `ala_package_designer` | `<home>/Documents/ala_package_designer` | `ee136cd6a056 dirty` | rs:78, go:15, cpp:1 | 1 | Cargo.toml | sha-256, sha256 | yes |
| `db-mc-indev` | `<home>/Documents/db-mc-indev` | `17b3099b7e08 dirty` | h:108, py:96, c:26, lua:5, ts:2, js:1 | 4 | none | blake3, ed25519, sha-256, sha256 | yes |
| `deadlock-model-forge` | `<home>/Documents/deadlock-model-forge` | `3675b791c865 dirty` | py:260, js:9, mjs:1, ps1:1, rs:1, sh:1 | 53 | none, dist:111 | blake3, ed25519, sha-256, sha256 | yes |
| `dl-enclave` | `<home>/Documents/dl-enclave` | `462ad767d12c dirty` | mjs:48, py:4, rs:3 | 0 | none | cosign, ed25519, gpg, sha-256, sha256, signify | yes |
| `one-lane` | `<home>/Documents/one-lane` | `none` | none | 0 | none | none | yes |
| `openlock` | `<home>/Documents/openlock` | `8c818aebfc8d dirty` | py:39, cs:29, js:29, ps1:8 | 3 | none, dist:7 | blake3, sha-256, sha256 | yes |
| `openlock_modern` | `<home>/Documents/openlock_modern` | `none` | py:65, sh:27, js:9, ps1:4 | 6 | none | blake3, ed25519, sha-256, sha256 | yes |
| `portal_shell` | `<home>/Documents/portal_shell` | `none` | go:71, py:2, sh:1 | 1 | go.mod | blake3, sha-256, sha256 | yes |
| `secure-shell` | `<home>/Documents/secure-shell` | `6191703720de` | mjs:57, js:11, py:4, rs:1, sh:1 | 1 | none | ed25519, sha-256, sha256 | yes |
| `secure_shell_v2` | `<home>/Documents/secure_shell_v2` | `e401698344b4 dirty` | py:28 | 0 | none | blake3, ed25519, sha-256, sha256 | yes |
| `shploingus-clean` | `<home>/Documents/shploingus-clean` | `4681e1808eea` | rs:430, sh:12, py:4, cpp:1 | 3 | Cargo.toml | sha-256, sha256 | yes |
| `soul-lens` | `<home>/Documents/soul-lens` | `ca311a4fb0f5 dirty` | js:28, py:15, ps1:2 | 5 | none, dist:2 | sha-256, sha256 | yes |
| `testport1` | `<home>/Documents/testport1` | `d3151222e3c2 dirty` | rs:86, py:5 | 2 | Cargo.toml | sha-256, sha256 | yes |
| `AWSO_BSPT-main` | `<home>/Downloads/AWSO_BSPT-main` | `none` | py:9, js:1, sh:1 | 0 | none | ed25519, gpg, sha-256, sha256 | yes |
| `Reduced_CSDK_13` | `<home>/Downloads/Reduced_CSDK_13` | `none` | js:4 | 4 | none | blake3, sha256 | yes |
| `citadel_compiler` | `<legacy-home>/Documents/citadel_compiler` | `none` | none | 0 | none | none | yes |
| `Project8_Staging` | `<legacy-home>/Documents/Documents/deadlockpreview/Project8Staging` | `none` | js:1, lua:1 | 0 | none | none | yes |
| `Reduced_CSDK_10_Staging` | `<legacy-home>/Documents/Documents/deadlockpreview/Project8Staging/Reduced_CSDK_10` | `none` | js:1 | 0 | none | none | yes |
| `open_deadlock_core_10_D` | `<legacy-home>/Documents/open_deadlock_core` | `none` | none | 0 | none | none | yes |
| `open_deadlock_core_11_D` | `<legacy-home>/Documents/open_deadlock_core11` | `none` | none | 0 | none | none | yes |
| `Reduced_CSDK_10_D` | `<legacy-home>/Documents/Reduced CSDK 10` | `none` | none | 0 | none | none | yes |
| `Reduced_CSDK_12_D` | `<legacy-home>/Documents/Reduced_CSDK_12` | `none` | none | 0 | none | none | yes |
| `citadel_lua` | `<legacy-home>/Downloads/citadel_lua` | `none` | lua:1 | 0 | none | none | yes |
| `Community_SDK_11` | `<legacy-home>/Downloads/Community SDK 11` | `none` | none | 0 | none | none | yes |
| `Deadlock_Compiler_Assistant` | `<legacy-home>/Downloads/Deadlock Compiler Assistant Tool` | `none` | py:1 | 0 | none | none | yes |
| `Reduced_CSDK_12_Downloads` | `<legacy-home>/Downloads/Reduced_CSDK_12` | `none` | none | 694 | none | none | yes |

| Archive-only project | Archive | Contains | Lineage |
|---|---|---|---|
| `dota-0423lite` | `<drive-F>/Downloaded Files/dota-0423lite_ship.zip` | `dota-0423lite_ship` | archive class: ala |
| `portal_rust` | `<drive-F>/Downloaded Files/portal_rust.zip` | `portal_rust` | archive class: portal |
| `Bonsai-demo` | `<home>/Bonsai-demo.zip` | `.agents, agent_uploads, community-benchmarks, .git` | archive class: ala, bspt |
| `business-mind` | `<home>/business-mind.zip` | `app, .ruff_cache, certs, docs` | archive class |
| `cua-mc-bot` | `<home>/cua-mc-bot.zip` | `seasons, cua_mc_bot, tests, .runtime` | archive class |
| `openlock-reference` | `<home>/Documents/popit_base/references/OPENLOCK-REV06-SOURCE-AND-VECTORS.zip` | `vectors, reference_frames, source, OPENLOCK-CONFLUENT-DREAMS-INTERLINE-REV06.md` | archive class: family, openlock, popit |
| `open_deadlock_core` | `<legacy-home>/Documents/Documents/open_deadlock_core10.zip` | `Reduced CSDK 10` | family-owned CSDK checkout; not the official CSDK checkout |
| `Reduced_CSDK` | `<legacy-home>/Documents/Documents/Reduced_CSDK_12.zip` | `game, content, crashy_projected_particles.txt` | family-owned CSDK checkout; not the official CSDK checkout |
| `Community_SDK` | `<legacy-home>/Downloads/Community SDK 11.zip` | `Community SDK 11` | family-owned CSDK checkout; not the official CSDK checkout |
| `deadlock-compiler-assistant` | `<legacy-home>/Downloads/Deadlock Compiler Assistant Tool.zip` | `Deadlock Compiler Assistant Tool` | archive class: deadlock |

This block is generated from `civilian-restore/probes/family_project_audit.py`.
Refresh it from the canonical record. Do not hand-edit it.
Block digest: `blake3:88026d8c5051`.
**family-project-audit:end**
