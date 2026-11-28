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
