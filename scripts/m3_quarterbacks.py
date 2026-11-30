"""M3 star power: each starting quarterback's Wikipedia pageview baseline before the season.

1. Starting quarterbacks come from home_qb_name / away_qb_name in games.csv.
2. Spot check: compare them with the player who threw the most passes for that
   team in the play-by-play.
3. Resolve each name to a Wikipedia article (redirects and disambiguation pages
   handled) and write every match to data/reference/qb_title_matches.csv, with
   the unsure ones marked for review.
4. Star power for a quarterback in a season = median daily views over the 60
   days before that season's first game, so it only uses preseason data.
"""

import json

import pandas as pd

from why_we_watch import features, paths, wikipedia

BASELINE_DAYS_BEFORE_SEASON = 60


def starting_quarterbacks(games):
    home = games[["game_id", "season", "home_team", "home_qb_name"]].rename(
        columns={"home_team": "team", "home_qb_name": "qb_name"})
    away = games[["game_id", "season", "away_team", "away_qb_name"]].rename(
        columns={"away_team": "team", "away_qb_name": "qb_name"})
    return pd.concat([home, away], ignore_index=True)


def spot_check_against_play_by_play(starters):
    """Share of team-games where the listed starter is also the team's main passer.

    The play-by-play abbreviates names ("P.Mahomes"), so we compare first
    initial + last name.
    """
    main_passers = []
    for season in paths.SEASONS:
        plays = pd.read_parquet(paths.NFLVERSE_DIR / f"play_by_play_{season}.parquet",
                                columns=["game_id", "season_type", "posteam", "passer_player_name", "pass_attempt"])
        plays = plays[(plays["season_type"] == "REG") & (plays["pass_attempt"] == 1)]
        attempts = plays.groupby(["game_id", "posteam", "passer_player_name"]).size().reset_index(name="attempts")
        attempts = attempts.sort_values("attempts", ascending=False).drop_duplicates(["game_id", "posteam"])
        main_passers.append(attempts.rename(columns={"posteam": "team", "passer_player_name": "main_passer"}))
    main_passers = pd.concat(main_passers)

    checked = starters.merge(main_passers, on=["game_id", "team"], how="inner")

    def short_name(full_name):
        parts = str(full_name).replace(".", " ").split()
        return (parts[0][0] + "." + parts[-1]).lower() if len(parts) >= 2 else str(full_name).lower()

    def short_pbp_name(pbp_name):
        parts = str(pbp_name).split(".")
        return (parts[0][0] + "." + parts[-1]).lower() if len(parts) >= 2 else str(pbp_name).lower()

    checked["agrees"] = [short_name(listed) == short_pbp_name(passer)
                         for listed, passer in zip(checked["qb_name"], checked["main_passer"])]
    return checked


def preseason_baselines(qb_titles, games):
    first_game_of_season = games.groupby("season")["gameday"].min()
    rows = []
    for match in qb_titles.itertuples():
        if not match.resolved_title:
            continue
        daily_views = wikipedia.daily_views_for_titles([match.resolved_title])
        for season, first_day in first_game_of_season.items():
            window_end = pd.Timestamp(first_day) - pd.Timedelta(days=1)
            window_start = window_end - pd.Timedelta(days=BASELINE_DAYS_BEFORE_SEASON - 1)
            rows.append({
                "qb_name": match.player_name,
                "season": season,
                "qb_preseason_daily_views": float(daily_views[window_start:window_end].median()),
            })
    return pd.DataFrame(rows)


def main():
    all_games = pd.read_csv(paths.NFLVERSE_DIR / "games.csv")
    games = all_games[all_games["season"].isin(paths.SEASONS) & (all_games["game_type"] == "REG")]
    games = features.fix_qb_names(games)
    starters = starting_quarterbacks(games[games["result"].notna()])

    checked = spot_check_against_play_by_play(starters)
    disagreements = checked[~checked["agrees"]]
    disagreements.to_csv(paths.RESULTS_DIR / "m3_qb_spot_check_disagreements.csv", index=False)

    qb_names = sorted(starting_quarterbacks(games)["qb_name"].dropna().unique())
    matches = []
    for name in qb_names:
        matches.append(wikipedia.resolve_quarterback_title(name))
    qb_titles = pd.DataFrame(matches)
    qb_titles["needs_review"] = qb_titles["confidence"] != "sure"
    qb_titles.to_csv(paths.REFERENCE_DIR / "qb_title_matches.csv", index=False)

    baselines = preseason_baselines(qb_titles, games)
    baselines.to_parquet(paths.PROCESSED_DIR / "qb_preseason_views.parquet")

    summary = {
        "starter_team_games_checked": int(len(checked)),
        "starter_agrees_with_main_passer": float(checked["agrees"].mean()),
        "distinct_quarterbacks": int(len(qb_titles)),
        "qb_title_confidence_counts": qb_titles["confidence"].value_counts().to_dict(),
    }
    (paths.RESULTS_DIR / "m3_qb_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))
    print(qb_titles[qb_titles["needs_review"]].to_string())


if __name__ == "__main__":
    main()
