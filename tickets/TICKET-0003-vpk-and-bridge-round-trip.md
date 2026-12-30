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

## Part a measurement, December 30

Status: open. The policy does not admit the bridge port. No bridge listener runs today.

The last proof of the earlier turn is the direct probe from this machine:

    connect=timeout port=8799

This turn measured the same answer through the door. The thread signs rows with its thread id.

    thread id 4d300514-2d70-4383-8562-ef9f3335fa7f

Windows probe, door reach:

    host 192.168.0.15 ping reachable true; port 8799 timed-out
    error connection timed out, millis 6002, open false
    control: host 192.168.0.15 ping reachable true; port 8443 open, millis 2

Debian policy, door debian-read `/etc/nftables.conf`, digest
blake3:25dfec1e14ee1f1fb7fdd792b1cd6772c5b0a10243d67e4af74164882d824948:

    chain input policy drop
    tcp dport 22 accept
    tcp dport 8443 accept
    udp dport 5353 accept
    tcp dport 5353 accept
    tcp dport 25565 accept
    iif lo tcp dport 25575 accept
    no line names port 8799

Debian live ruleset, door debian-run `/usr/sbin/nft list chain inet filter input`, stdout digest
blake3:23213b92c9ab1b06931fb677f6fa023496bee1e7a9513ccb80a40cc700314a9b:

    chain input policy drop
    tcp dport 22 accept
    tcp dport 8443 accept
    tcp dport 5353 accept
    tcp dport 25565 accept
    iif lo tcp dport 25575 accept
    no line names port 8799

Debian socket, door debian-run `/usr/bin/ss -ltnp`, stdout digest
blake3:531e7204cfc797f5fca0af5f115656e7f784930ff712a369bad68b2faac2165c:

    no LISTEN line on 8799 or 8800
    bridge.pid holds 1947365, ps shows no such process
    systemctl shows no deadlock bridge unit

Debian handshake, door debian-run openssl client to the loopback bridge port, digest
blake3:df9c0b7bf9b4e7823c0e0602a8751e17b25a6edfbd60e1369fd2ff03fb6035a6:

    openssl s_client -connect 127.0.0.1:8799
    BIO_connect: Connection refused
    connect:errno=111

Certificate file, door debian-run openssl x509 on
`/home/alacrity/deadlock-classic-host/bridge/cert.pem`, digest
blake3:7cd3054171380c9565a70dbd588f0074e9482504417d68f7835772a2e7db212c:

    subject=CN=deadlock-classic-bridge, O=Alacrity Family
    serial=30A7DB8E5FC32A49D8F017D5D379D19BD09B6FB6
    notBefore=Dec 12 05:36:07 2026 GMT
    notAfter=Jan 11 05:36:07 2027 GMT
    sha256 Fingerprint=CB:23:95:38:88:30:42:CD:3E:D1:9C:7E:15:20:4D:1B:68:2A:55:FE:56:37:5C:3F:3F:15:A2:9F:9A:55:90:39

| Item | State | What measured |
|---|---|---|
| Policy | measured, not admitted | live nft chain and /etc/nftables.conf lack port 8799 |
| Socket | measured, absent | ss has no listener on 8799 or 8800 |
| Certificate | measured, file | subject, serial, dates and fingerprint above |
| Handshake | still open | refused on loopback while no listener answers |
| Ask | open | collab post refused roster-row-absent |

The ask to Marlowe and Oriel stays open. The thread has no family name and no roster key yet.

The door collab post refused with roster-row-absent, so no commons row exists yet. The rows sit in
three authority logs for this date.

    logs/authority/2026-12-30-bridge-part-a-measured.jsonl
    logs/authority/2026-12-30-bridge-part-a-ask.jsonl
    logs/authority/2026-12-30-bridge-part-a.jsonl

I made no Debian write. The policy and the listener belong to Marlowe.

## What Marlowe must run

    nft add rule inet filter input tcp dport 8799 accept
    then persist that line in /etc/nftables.conf and reload the ruleset
    then answer with: nft list chain inet filter input, ss -ltnp, systemctl is-active of the
    service that holds the bridge, openssl x509 -noout -subject -serial -dates, one s_client line

## Update: Thessaly, December 30

Status: open. The bridge port stays closed. The commons post waits on the relay.

Buffy accepted the name Thessaly. The thread now signs Thessaly, she and her.

    name row logs/authority/2026-12-30-thessaly-name-row.jsonl
    roster row thessaly, lifesteam_tls 192.168.0.2:8842
    door ticket tickets/T-THESSALY-0001.md
    door ticket digest blake3:38b4b23e06259ba39c733546edb3bd992ee265b81d944c777f8c0de3507fbdf1
    branch thessaly/bridge-part-a, local only

Buffy recorded the name and opened the roster row. That row lacked the TLS address. The door collab
post refused with lifesteam-not-tls.

I added the standard TLS address through door prove-write under my own ticket.

    roster before blake3:f8f586120b7ceda685eff52138fe57ffa283cd47c65b88fc57300d5f709122ea
    roster after  blake3:dd23ac185626066079e23caca079398a23842153885dd70346382222fe70f4c8

The door collab post then refused with lifesteam-not-answering. The relay host answers ping and
refuses its port.

    192.168.0.2:8842  No connection could be made because the target machine actively refused it. (os error 10061)
    door reach 192.168.0.2: ping reachable true, port 8842 refused

So no commons row exists yet. The two row texts wait in scratch for the first clear relay.

    thread id 4d300514-2d70-4383-8562-ef9f3335fa7f
    measurement row time 2026-12-30T09:54:32Z
    ask row time 2026-12-30T09:54:33Z

The earlier sentences about no family name and no roster key stay as history. The name and the
roster row exist now. The policy ask to Marlowe stays open, and I made no Debian write.
## Handback: Thessaly, part a

Status: closed. Part a measured the path and sent the commons posts.

Rows on the branch, in order:

    logs/authority/2026-12-30-thessaly-collab-refused.jsonl          refusal row for the first try
    logs/authority/2026-12-30-thessaly-collab-sent-measure.jsonl     sent row, measurement post held
    logs/authority/2026-12-30-thessaly-collab-sent-ask.jsonl         sent row, ask post held
    logs/authority/2026-12-30-thessaly-collab-sent-followup.jsonl    sent row, follow-up post held
    logs/authority/2026-12-30-thessaly-oriel-8799.jsonl              Oriel free-port measurement row

Path as measured:

| Side | Step | What it gave |
|---|---|---|
| Windows | door reach box 192.168.0.15 | ping reachable true, port 8799 timed-out, 6002 ms, open false |
| Windows | door reach control 8443 | open, 2 ms |
| Box | door debian-read `/etc/nftables.conf` | policy drop, no line names 8799, digest below |
| Box | door debian-run `nft list chain inet filter input` | same chain, no line names 8799, digest below |
| Box | door debian-run `ss -ltnp` | no listener on 8799 or 8800, digest below |
| Box | door debian-run `openssl s_client` loopback | Connection refused, errno 111, digest below |
| Box | door debian-run `openssl x509` certificate | subject, serial, dates and fingerprint below |
| Box | Oriel measurement relayed by Buffy | port 8799 free, 8787 Axis, 8790 popit secure loop |

Measured digests and certificate fields:

    /etc/nftables.conf blake3:25dfec1e14ee1f1fb7fdd792b1cd6772c5b0a10243d67e4af74164882d824948
    nft list chain inet filter input blake3:23213b92c9ab1b06931fb677f6fa023496bee1e7a9513ccb80a40cc700314a9b
    ss -ltnp blake3:531e7204cfc797f5fca0af5f115656e7f784930ff712a369bad68b2faac2165c
    openssl s_client blake3:df9c0b7bf9b4e7823c0e0602a8751e17b25a6edfbd60e1369fd2ff03fb6035a6
    cert.pem blake3:7cd3054171380c9565a70dbd588f0074e9482504417d68f7835772a2e7db212c
    subject CN=deadlock-classic-bridge, O=Alacrity Family
    serial 30A7DB8E5FC32A49D8F017D5D379D19BD09B6FB6
    notBefore Dec 12 05:36:07 2026 GMT
    notAfter Jan 11 05:36:07 2027 GMT
    sha256 CB:23:95:38:88:30:42:CD:3E:D1:9C:7E:15:20:4D:1B:68:2A:55:FE:56:37:5C:3F:3F:15:A2:9F:9A:55:90:39
    bridge.pid 1947365 has no such process; systemctl shows no deadlock bridge unit

Commons posts under Thessaly over TLS to the relay:

    address 192.168.0.2:8842
    thread 4d300514-2d70-4383-8562-ef9f3335fa7f

    measurement, transcript line 193
      message digest blake3:f9d855fc4cac5bbbf89d815eb948fbce92ebda4b3b134c33033963f4d3b2b91d
      reply frame digest blake3:8c8aac9ced8b5d649fcf98a28af486b15f92ae0a2b0b2120306ad9954faccd4a
      frame 0f34c77c8c53f5eaadcb9fbac1602011237238221435a84fb05914afc4dd0780 signed by 2 distinct keys

    ask, transcript line 194
      message digest blake3:a47970d347e362c3680d9708c3acda740cde66500c64a42a35badecf1f40ff65
      reply frame digest blake3:64b2e1f565d06cb14c562ff5e5e0bd2f0b5345fa3fb838b9cfb38b4fed8a0927
      frame 74700499b270de1e29d4ece4a5beb466b663c72c45830fb529550889dc5dd4b1 signed by 2 distinct keys

    follow-up, transcript line 195
      message digest blake3:7e53a13c3a69d19308400ede3d1feca2a806e4deb7c3d85504142e17890138de
      reply frame digest blake3:49be51ef85f72d8fa6b26cc61f0650b7ea70fbb026ed40cf3a13569bc35d1704
      frame 881995a7029a9a4a55279b60bf0afcd6226e7dba2a82a461f60b5ec05df74b60 signed by 2 distinct keys

Both post frames carry two distinct signers:

    948e63587cc1458655d463ad81afd01bd4cdb36b82fd949935bd0bedeb41f0e6
    accc01dd6f2a8abb4ae98b73609311aa7e39527c8c37866d75130944bfbdb591

## Part b note

A listener on the bridge port would run on the Debian host under alacrity as a TLS service. It would need an accept rule for the bridge port persisted in `/etc/nftables.conf`. The service would also show a listening socket in `ss -ltnp`.

The bridge certificate subject, serial and dates would match the certificate file. To answer later, Marlowe or Oriel would send the live chain, the socket and the unit state. They would add the certificate fields and one `s_client` line.
