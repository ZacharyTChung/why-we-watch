"""M2: playoff and division leverage for every regular season game, 2021-2026.

Each season-week is saved on its own, so an interrupted run picks up where it
stopped and a finished week is never simulated twice.
"""

import time

import pandas as pd

from why_we_watch import elo, paths, simulate

LEVERAGE_WEEK_DIR = paths.PROCESSED_DIR / "leverage_by_week"
LAST_2026_WEEK = 13  # the next unplayed week as of the data freeze


def weeks_to_score(season):
    if season == paths.CURRENT_SEASON:
        return range(1, LAST_2026_WEEK + 1)
    return range(1, 19)


def main():
    all_games = pd.read_csv(paths.NFLVERSE_DIR / "games.csv")
    LEVERAGE_WEEK_DIR.mkdir(parents=True, exist_ok=True)
    for season in paths.SEASONS:
        # Fit the spread-to-win-chance curve only on seasons before this one (no leakage).
        sigma = simulate.fit_spread_sigma(all_games, before_season=season)
        season_games = all_games[(all_games["season"] == season) & (all_games["game_type"] == "REG")]
        for week in weeks_to_score(season):
            save_path = LEVERAGE_WEEK_DIR / f"{season}_{week:02d}.parquet"
            if save_path.exists():
                continue
            started = time.time()
            ratings = elo.ratings_before(all_games, season, week)
            week_leverage = simulate.simulate_week(season_games, week, ratings, sigma)
            week_leverage["season"] = season
            week_leverage["week"] = week
            week_leverage.to_parquet(save_path)
            print(f"{season} week {week}: {time.time() - started:.1f}s", flush=True)

    every_week = [pd.read_parquet(path) for path in sorted(LEVERAGE_WEEK_DIR.glob("*.parquet"))]
    pd.concat(every_week).to_parquet(paths.PROCESSED_DIR / "leverage.parquet")


if __name__ == "__main__":
    main()
