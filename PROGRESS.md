# Progress log

## Status at a glance
- YOUTUBE_API_KEY and WIKIMEDIA_CONTACT_EMAIL: **missing** (no .env). Running on the CLAUDE.md section 6 fallback: Wikipedia lift is the main outcome, and the YouTube parts are coded and tested but not run.
- Python 3.12 venv at `.venv` (system Python is 3.14, which PyMC does not support yet). PyMC 6.4 installed fine.

## M1. Data audit (2026-11-30) — done except YouTube
- Built: download.py (cached downloads, offline mode), wikipedia.py (team pageviews, title checks, quarterback title resolver), youtube.py and match_videos.py (ready, waiting on the key), scripts/m1_audit.py, results/m1_audit.md and the pageview chart.
- Key numbers: 1,631 regular season games for 2021-2026 (2022 has 271 because of the canceled BUF-CIN game; 178 of the 272 2026 games done at the freeze). 32 team articles, 2021-05-01 to 2026-11-29. Washington's old title is summed in. No lasting view drops.
- Skipped: the YouTube audit and the **go/no-go highlight coverage check (not run, no key)**.
- Reference data added: data/reference/streaming_exclusives.csv (20 games, sourced; one row, 2023 BUF@LAC on Peacock, has low confidence), data/reference/playoff_seeds.csv.
- Open question: the Wikimedia contact email. Requests currently go out with a descriptive User-Agent but no email.
