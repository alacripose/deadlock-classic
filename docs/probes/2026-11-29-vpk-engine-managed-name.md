# 2026-11-29 VPK engine-managed name

## What was asked

Owner, 2026-11-29. The VPK version was correct. The installed filename was wrong. The work must use a branch and the project probe record.

## What changed

| File | Change |
|---|---|
| `classic/vpk.py` | default install name is `pak03` |
| `classic/cli.py` | `install-vpk --name` defaults to `pak03` |
| `tests/test_vpk.py` | install target is `pak03_dir.vpk` |
| `docs/CSDK13.md` | engine-managed install path and command |
| `README.md` | installed name, size and digest |
| `docs/STATUS.md` | installed name, size and digest |
| `docs/PAYLOAD.md` | install command names the engine slot |
| `probes/vpk_engine_name.py` | read-only engine-name probe |

The addon source name is `deadlock_classic`. The engine-managed installed name is `pak03_dir.vpk`.
The installed file was renamed in place. The 4,956,335-byte VPK is unchanged.

## What was measured

| Run | Result |
|---|---|
| `python -m unittest tests.test_vpk -q` | 6 tests, 0 failed |
| `python probes/vpk_engine_name.py --game <client> --dist dist/deadlock_classic_dir.vpk` | `ok: true` |
| `python tools/prose_check.py` | 10 findings in existing copy |

| Probe check | Reading |
|---|---|
| `engine_name` | true |
| `default_name` | true |
| `target_present` | true |
| `legacy_absent` | true |
| `dist_present` | true |
| `target_bytes` | 4,956,335 |
| `target_sha256` | `7d020c2c8837e07be2a09c09774e3aa3c4d27e847defc0d425c701c48c3c44ea` |
| `dist_sha256` | `7d020c2c8837e07be2a09c09774e3aa3c4d27e847defc0d425c701c48c3c44ea` |
| `digest_match` | true |

The branch is `fix/engine-managed-vpk-name`.

## What is not measured

No full test suite was run for this branch. The repository pre-commit was not run. The prose gate held ten findings in existing copy. No commit was made.

The probe reads the installed file and the default code path. It does not prove that the engine loaded the addon. A fresh client load after the rename is a separate reading.
