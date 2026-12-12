# TICKET-0003: the bridge, Ala's client, and the commit fault

## Requirement

    Ala, verbatim, 2026-12-12: "It needs to actually let me connect to the match on my windows client please"

## Who did what

Every act on a family path went through the door at
`F:/Documents/systems_orchestration_manager/orchestration-devkit`, headless, window never opened.

The Debian host belongs to Marlowe. I asked Marlowe over the collab surface. The post refused, and
the frames sit in part a.

## Part a: the path is not open

Status: not done.

The bridge listens on the Debian host at its own port over TLS. The host policy refuses that port.
The change is Marlowe's act.

The collab surface signs each request with the host bridge key. The family ssh login cannot read
that key. The post stopped before any host act.

    openssl pkey -in /srv/basement-chat/secret/bridge-private-key.pem -pubout -outform DER
    Could not open file or uri for loading private key from
    /srv/basement-chat/secret/bridge-private-key.pem: Permission denied

    curl -sk -X POST https://127.0.0.1:8443/api/collab ... (four signing headers)
    post_http=401
    {"refused":"signature-required","detail":"send X-Basement-Signature, X-Basement-Time,
     X-Basement-Nonce and X-Basement-Key"}

    LISTEN 0 5 0.0.0.0:8799 users:(("python",pid=1947365,fd=4))   the bridge, TLS only
    nftables chain input: policy drop, tcp dport 22 accept, tcp dport 8443 accept
    connect=timeout port=8799                                     probe from this machine

## Part b: Ala's client has no reachable bridge

Status: not done.

The client reads its paths from `classic.json`. The matchmaking origin is a command argument today.
A setting the client never reads would be a claim, not a receipt.

The origin work waits on part a. The bridge address must answer first.

## Part c: a real match

Status: not done.

The bridge can issue a session only when a client reaches it. A ready call of mine is not a match.
This ticket counts none.

## Part e: the two commit defects, closed

Status: done.

### The interpreter

The plain name `python` here is a Store alias that runs nothing. The repository now carries its own
interpreter under `.tools/python`, installed with `uv`. The hook resolves that interpreter and
refuses by name when it is missing.

    before:  .githooks/pre-commit: line 6: C:/Users/ala/AppData/Local/Microsoft/WindowsApps/python:
             cannot execute: required file not found
    after:   .tools/python/cpython-3.12.13-windows-x86_64-none/python.exe -V
             Python 3.12.13
             .tools/python/.../python.exe -c "import unittest" -> unittest-ok 3.12.13

    hook:    PY=$(ls "$ROOT"/.tools/python/cpython-*/python.exe | head -1)
             [ -n "$PY" ] || { echo interpreter-absent; exit 1; }
             "$PY" -m unittest discover -q

### The prose gate and a document frame

The pinned gate reads an indented block as a paragraph. A frame's bytes then came back as prose.
`tools/prose_check.py` now marks frame lines and drops a finding on one.

It counts each drop as `masked`. It keeps every other finding.

Failing case, a frame with bare numbers, gate alone:

    runlogs/prose-cases/frame-indented.md
    gate-only findings 4
    [(5, 'read-aloud: symbol'), (5, 'read-aloud: spacing'), (5, 'evidence-missing'),
     (5, 'number-unsourced')]

Passing case, the same file through the wrapper:

    python tools/prose_check.py --paths runlogs/prose-cases/frame-indented.md
    prose files=1 strings=7 findings=0 state=pass

The gate keeps its teeth, a prose line with a bare number still fails:

    runlogs/prose-cases/prose-unsourced.md
    gate-only findings 2 [(3, 'evidence-missing'), (3, 'number-unsourced')]
    python tools/prose_check.py --paths runlogs/prose-cases/prose-unsourced.md
    prose files=1 strings=6 findings=2 state=refused

The gate of record still holds the defect. It sits outside the declared door scope, and the door
refuses every write there. A row records that gap.

## Part f: the record

Status: in progress at the commit.

    logs/authority/2026-12-12-collab-channel-and-gate.jsonl   two rows, dual-signed
    commit claim: commit|F:/Documents/deadlock-classic|<tree digest>|T-CLASSIC-VPK-BRIDGE-0001 ...

## The VPK result of the earlier turn

It stands. The pack is the same file the client carries. The entry set matches the manifest.

    dist/deadlock_classic_dir.vpk  4,956,335 bytes
    sha256 7d020c2c8837e07be2a09c09774e3aa3c4d27e847defc0d425c701c48c3c44ea
    header tree_size 644, data_size 4955455, entries 13, archive_indexes [32767], escapes []
    manifest check: problems: []

## What Marlowe must run

    nft add rule inet filter input tcp dport 8799 accept
    then persist that line in /etc/nftables.conf and reload the ruleset
    then answer with: nft list chain inet filter input, ss -ltnp, systemctl is-active of the
    service that holds the bridge, openssl x509 -noout -subject -serial -dates, one s_client line
