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

## M3. One row per game (2026-11-30) — done (YouTube outcome empty)
- data/processed/games_table.parquet: 1,537 completed regular season games (2021-2025 all, 2026 through Week 12 Sunday). All columns are in docs/data_dictionary.md.
- Check passes: no unexplained missing values (results/m3_missing_values.md). wiki_lift is missing for the 10 games on 2026-11-29 (their day after is past the freeze), and log_highlight_views is empty (no key).
- Leakage test passes (tests/test_features.py).
- Quarterbacks: 129 matched to Wikipedia, all "sure" (opening text says quarterback). The 2 nflverse name typos are fixed in data/reference/qb_name_fixes.csv. Starter spot check: 95.0% agree with the play-by-play main passer.
- Found: one-day Wikipedia lift overstates night slots (UTC day boundary). See the decision log below.
- 18 streaming-exclusive games are in the table.

## M4. TV audience check — done (data collected by Claude, awaiting Zach's spot-check)
- data/reference/tv_audiences.csv: 73 sourced 2025 national-window games (68 like-for-like). Collected by Claude on 2026-11-30, marked in the file header, with 10 rows flagged spot_check=True. Skipped: 2025_07_HOU_SEA (only a doubleheader average was published).
- Spearman with TV viewers, 95% bootstrap CI, as measured / slot-adjusted:
  - raw views 0.48 [0.25, 0.67] / 0.40 [0.16, 0.65]
  - excess 0.45 [0.22, 0.65] / 0.37 [0.11, 0.61]
  - two-day lift 0.37 [0.11, 0.58] / 0.24 [-0.05, 0.48]
  - one-day lift 0.30 [0.02, 0.54] / 0.17 [-0.14, 0.46]
- All differences from raw views are within noise (n=68). YouTube: pending key.

## M5. Explanation model — WAITING ON ZACH
- docs/hypotheses.md is created. Zach writes his predictions there before any model is fit (CLAUDE.md section 3, stop 4).
- Model code is written and tested on synthetic data but has not been run on real data: src/why_we_watch/models.py (PyMC multi-membership with brand = market + premium, ridge cross-check with blocked CV, week bootstrap) and tests/test_models.py (including the test that week shifts can't fake an effect).
- Outcomes: see the decision log. Main = wiki_excess until the YouTube key works and the M1 coverage check passes, then log_highlight_views. Surge outcome for drama and stakes = wiki_lift (two-day). As of 2026-11-30 no .env file exists in ~/why-we-watch, so the YouTube pull has not run.
- Next steps after "go": scripts/m5_explain.py (PyMC + ridge, both outcomes, robustness), then M6, then M7.

## Decision log
- 2026-11-30 (Zach): the main Wikipedia outcome is now the **two-day lift** (average of game day and the day after, UTC) as `wiki_lift`. The one-day version is kept as `wiki_lift_one_day` for robustness, and drama and slot are reported on both. Reason: with UTC days, the one-day measure includes the live finish only for night games, which biases drama as well as slot. Effect: correlation of lift with late_swing rises from 0.074 to 0.120, and the night-slot gap over Sunday early shrinks by about half.
- 2026-11-30 (Zach): 2023 BUF@LAC is confirmed as a Peacock exclusive (NBC Sports Group press release), now high confidence. All 20 streaming rows are high confidence.
- 2026-11-30: Nov 30 pageviews (the day after the 10 games on Nov 29) were not published yet at 23:47 UTC. download.py now fetches those days as a separate extension file that is cached only once complete, and scripts/m3_build_games_table.py rebuilds team views every run, so **the next run fills those 10 games automatically**.
- 2026-11-30 (Zach, applied by scripts/m4_tv_proxy_check.py): **main Wikipedia outcome = wiki_excess** (both teams' two-day views minus their baselines, in counts, asinh(x / 2,100)).
  - Reason: lift divides each team's baseline out, so brand effects on lift would mean "surge compared with the team's own normal", not how much attention the game drew. Excess keeps brand in.
  - Rule: use excess unless it tracks TV clearly worse than raw views. It did not: excess minus raw is -0.03 [-0.11, +0.04] as measured and -0.04 [-0.12, +0.03] slot-adjusted.
  - Two-day wiki_lift stays as the "surge" outcome for drama and stakes, and one-day lift is a robustness check.
- 2026-11-30 (Zach): once the YouTube key works and the M1 coverage check passes, log highlight views become the overall main outcome and get the same M4 checks (the script already includes them).
