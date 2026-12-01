# Why We Watch: what drives NFL fan attention

How much do team brand, late-game drama, playoff stakes and time slot each drive fan attention to an NFL game, and can attention be predicted before kickoff? Regular season games, 2021 through the 2026 season.

**Status: work in progress.** M1 to M4 are built; the explanation model (M5), the 2026 prediction test (M6) and the report (M7) are next. See [PROGRESS.md](PROGRESS.md) for the current state and [docs/explained.md](docs/explained.md) for a plain-English walkthrough of each step. The full write-up comes with M7.

## Rerun

```bash
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt -e .
cp .env.example .env   # add YOUTUBE_API_KEY and WIKIMEDIA_CONTACT_EMAIL
.venv/bin/python scripts/m1_audit.py
.venv/bin/python scripts/m2_leverage.py && .venv/bin/python scripts/m2_seed_check.py
.venv/bin/python scripts/build_team_markets.py && .venv/bin/python scripts/m3_quarterbacks.py
.venv/bin/python scripts/m3_build_games_table.py && .venv/bin/python scripts/m4_tv_proxy_check.py
.venv/bin/python -m pytest
```

Raw downloads are cached in `data/raw/` (not committed). Set `WHY_WE_WATCH_OFFLINE=1` to rerun from the cache with no network.

## Data credits

- [nflverse](https://github.com/nflverse): schedules, results and play-by-play with win probabilities.
- [Wikimedia pageviews API](https://wikimedia.org/api/rest_v1/): daily English Wikipedia article views.
- [YouTube Data API v3](https://developers.google.com/youtube/v3): official NFL highlight video statistics (raw API data is never committed, per the YouTube API Services terms).
- US Census Bureau Population Estimates (metro populations) and public network and NFL Media audience releases (see `data/reference/`).
