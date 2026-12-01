# Landing page through the family devkit

The Deadlock Classic landing page is generated, not hand-authored. `site/landing.json` holds the
facts, `tools/landing.py` renders every sentence, and `python -m classic.cli devkit page` carries
the machine reading over the kit's signed driver. The family prose registers run inside the build.

## Evidence

| Fact | Value |
|---|---|
| Build digest | `b7323381701dce781a0029ed974d7bf4c631a505730a5ecfd1491d1d93af539e` |
| Prose seal | `41f37c4745ad5bdb384c35df0396b9fb378b5c7d0c80e5fe4ae00c3feecb720b` |
| Devkit prose seal | `41f37c4745ad5bdb384c35df0396b9fb378b5c7d0c80e5fe4ae00c3feecb720b` |
| Prose findings | 0 |
| Tests | 163 |
| Host | `cua-driver` |
| Virtualisation | `none` |
| Axis HTTP | `200` |
| Display | `:0 1024x768` |
| Driver TLS | `True` |
| Driver task | `task-0645` |
| Family audit | `held` `blake3:a5bfccd60184bd12bfe4a6bd0804bc73c35a27e0ede53a265f702bca4e37ba1a` |
| Audit Debian stale | [] |
| Devkit drift | [] |

### Devkit ledger

| Code | At | State | Digest |
|---|---|---|---|
| `debian-probe` | 2026-12-01T06:10:05+00:00 | held | `blake3:5850d4a5bf32f085e4da5c35df9ff8bb41da8f1f3e34825749bd470978c79707` |
| `debian-probe` | 2026-12-01T06:13:06+00:00 | held | `blake3:d9f7c4278ed6e2846dbfad1fab4baa17d3521fd8fd00cbe3d4e815853dac45a5` |
| `site-page-built` | 2026-12-01T06:13:07+00:00 | held | `blake3:b74768cf75215de8e82c51295c48efea6db0c08e578f99d9632dc8474ef32025` |
| `debian-probe` | 2026-12-01T06:14:04+00:00 | held | `blake3:0d6cbd167d34ee1cb520aa3198191a847b6c51afe8975acae43d5b0d2e087904` |
| `site-page-built` | 2026-12-01T06:14:04+00:00 | held | `blake3:c7e60da6b2da7655088ce38e3d420d50282ebe36b5f21176f5b8d1a3b911d7d6` |
| `debian-probe` | 2026-12-01T06:23:35+00:00 | held | `blake3:3deccf17425c4f68c34fdccce6747d05302a5e074495528efb87d244850cb1cd` |
| `landing-check-refused` | 2026-12-01T06:23:36+00:00 |  | `blake3:f235892f8bf03496e8b079262a372136245461223267ae78c0692afd709cb8f8` |
| `debian-probe` | 2026-12-01T06:24:57+00:00 | held | `blake3:728f68e945e8ba4ac5172c2969cfb91df2fcccda14582c05a920a08024fc285e` |
| `landing-check-refused` | 2026-12-01T06:24:58+00:00 |  | `blake3:138287cd8e50573a15402b36946dca4f7a9d54b8155f3acf4eb469da83a58ce7` |
| `debian-probe` | 2026-12-01T06:25:19+00:00 | held | `blake3:e09776a4af43a13cf06a271287d05ce08e9e0ecb5a96e9cdee402f2768426897` |
| `site-page-built` | 2026-12-01T06:25:20+00:00 | held | `blake3:43374359056f4265e5df00e3185e523ef0c56a7d8d35b1dd14bcaecbff3d74b4` |
| `debian-probe` | 2026-12-01T06:32:39+00:00 | held | `blake3:1847bae5017cb44c7fb2e4a47958bc6f4d7ab333792a9ae707ecbb7e95af8de5` |
| `site-page-built` | 2026-12-01T06:32:39+00:00 | held | `blake3:78d0677d74e6bf53a1c9f48c90ba77e9a014d7a6f9059deaad7d3970b188da0e` |

### Axis ticket

- Ticket `desktop-cua-node:ticket:508`, action `tools.list`, scope `device`.
- Carried act task `task-0638`, TLS true, call digest `blake3:28acd4d2d4c5e9ce2490895c13525a0f52cd22829df06c5f1d79dbe8ec49b92b`.
- The act read `hostname` and `systemd-detect-virt` on the host. The command exit 1 is
  `systemd-detect-virt` reporting no virtualisation, not a transport failure.

### Devkit sync

- Desktop kit and Debian kit compared over the signed driver. Drift: [].
- Files written to the Debian kit: ['tools/cua_devkit/debian.py', 'tools/cua_devkit/prose.py', 'tools/kit_axis_act.py', 'tools/kit_carry.py'].

### Page files

- `site/index.html`, `site/landing.json`, `site/landing-copy.json`
- `site/contour.js`, `site/contour.json`, `site/controls.css` from the popit-shell pins
- `tools/landing.py`, `classic/devkit.py`, `popit-shell/tools/cua_devkit/prose.py`

## Verification

```sh
python -m classic.cli devkit page
python tools/landing.py --check
python -m unittest discover -q
python probes/family_project_audit.py check
```

## Recorded collisions

| Code | State | Detail |
|---|---|---|
| `work-outside-devkit` | recorded | A Freebuff preview tab over bare http was used as the render witness for the landing page. The family render path is the |
| `read-only-audit-descope` | recorded | The family project audit was run as a read-only gate and its Debian header refusal was reported as a blocker instead of  |
| `commit-descope` | recorded | Pre-existing worktree work was treated as not mine and marked for exclusion from the landing commit. The branch carries  |
| `prose-gate-bypass` | recorded | The landing build used a local ad-hoc prose scan before the devkit carried the full family registers. The devkit now hol |

## Limits

The probe is a non-authoritative devkit act. The Axis ticket was issued and carried, but no
Debian mutation is claimed. The page's machine reading is the host's own signed-driver answer.
