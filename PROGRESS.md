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

## M2. Season simulator and playoff leverage (2026-11-30) — done
- Built: elo.py, seeding.py (official tiebreakers through strength of schedule, two-team and multi-team rules), simulate.py (20,000 vectorized simulations per week), scripts/m2_leverage.py, scripts/m2_seed_check.py.
- **Seed check passes: 10 of 10 conference seedings for 2021-2025 reproduced exactly** (results/m2_seed_check.md).
- Leverage computed for 103 season-weeks (2021-2025 weeks 1-18, 2026 weeks 1-13), about 6-10 s per week. Spread sigma fit only on earlier seasons (13.3 points before 2021).
- Skipped: the nflseedR comparison, because R isn't installed. Simplifications: no simulated ties, and Elo is fixed within a simulated season (odds a bit overconfident).
