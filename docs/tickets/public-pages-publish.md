# Public pages publish ticket

GitHub issue 27 records the owner instruction from Ala.
The page writer `tools/landing.py` renders the landing, build, status and FAQ panels.
The pins in `site/landing.json` come from `README.md` and `docs/STATUS.md`.

## Current state

| Item | Value |
|---|---|
| Failed Pages run | `48785015869` on 2026-12-11 |
| Failed CI run | `48785015835` on 2026-12-11 |
| Live site build | `d5de40faf3ab10b437d63b2009f78d2ff1050426f50bf29454abdc38221b62d1` from 2026-12-09 |

The family prose gate stopped both workflows.
The writer check also refused passive voice in copy and pin rows.

## Work

- Regenerate every panel through `python tools/landing.py rebuild`.
- Keep the pinned family prose gate as the only prose detector.
- Run the gate over changed authored prose in CI.
- Run the writer check before every Pages deploy.
- Deploy the site on every push to main.
- Read the live page back after deploy.

## Acceptance

- CI passes on Ubuntu and Windows.
- The Pages workflow publishes the site from main.
- `python tools/landing.py --check` holds with 11 standards.
- `python tools/verify_live.py` matches live bytes to `site/index.html`.
- A browser shows all four panels with the family look and working scroll.

## Evidence

Ticket body, workflow runs, landing transcripts and browser capture sit on branch `family/pages-republish`.
The pull request links this ticket and issue 27.
