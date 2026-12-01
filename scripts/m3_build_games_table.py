"""M3: build data/processed/games_table.parquet and check it.

Check: no missing values in key columns unless the reason is logged in
results/m3_missing_values.md.
"""

import json

import pandas as pd

from why_we_watch import features, paths, wikipedia, youtube

KEY_COLUMNS = [
    "home_elo_pre", "away_elo_pre", "home_win_pct_before", "away_win_pct_before",
    "home_log_market", "away_log_market", "home_qb_log_views", "away_qb_log_views",
    "late_swing", "total_swing", "late_favorite_flips", "lead_changes", "final_margin",
    "home_playoff_leverage", "away_playoff_leverage", "slot", "games_in_same_window",
    "home_buzz", "away_buzz", "wiki_lift", "wiki_excess", "log_highlight_views",
]


def explain_missing(games, column):
    """Plain-English reason for the missing values in one column."""
    missing_rows = games[games[column].isna()]
    if column == "log_highlight_views" and not youtube.has_api_key():
        return "YOUTUBE_API_KEY is missing, so no highlight views exist yet (all rows)."
    if column.endswith("qb_log_views"):
        side = column.split("_")[0]
        names = sorted(missing_rows[f"{side}_qb_name"].fillna("(no name)").unique())
        return "No Wikipedia article was found for: " + ", ".join(names)
    if column in ("wiki_lift", "wiki_excess"):
        return "Day-after pageviews are not out yet (day after the data freeze): " + ", ".join(missing_rows["game_id"])
    return "UNEXPLAINED: " + ", ".join(missing_rows["game_id"].head(20))


def main():
    all_games = pd.read_csv(paths.NFLVERSE_DIR / "games.csv")
    # Rebuilt from the cache each run so any newly published days (the day
    # after the last games before the freeze) are picked up automatically.
    team_views = wikipedia.team_daily_views()
    team_views.to_parquet(paths.PROCESSED_DIR / "team_daily_views.parquet")
    markets = pd.read_csv(paths.REFERENCE_DIR / "team_markets.csv", comment="#")
    qb_views = pd.read_parquet(paths.PROCESSED_DIR / "qb_preseason_views.parquet")
    leverage = pd.read_parquet(paths.PROCESSED_DIR / "leverage.parquet")
    streaming = pd.read_csv(paths.REFERENCE_DIR / "streaming_exclusives.csv", comment="#")

    highlight_views = None
    highlight_path = paths.PROCESSED_DIR / "highlight_views.parquet"
    if highlight_path.exists():
        highlight_views = pd.read_parquet(highlight_path)

    games = features.build_games_table(all_games, team_views, markets, qb_views, leverage, streaming,
                                       highlight_views)
    games.to_parquet(paths.PROCESSED_DIR / "games_table.parquet")

    lines = ["# M3 missing values in key columns", "", f"Rows: {len(games)}", "",
             "| Column | Missing | Reason |", "|---|---|---|"]
    unexplained = 0
    for column in KEY_COLUMNS:
        missing_count = int(games[column].isna().sum())
        if missing_count == 0:
            continue
        reason = explain_missing(games, column)
        unexplained += int(reason.startswith("UNEXPLAINED"))
        lines.append(f"| {column} | {missing_count} | {reason} |")
    lines += ["", f"Columns with unexplained missing values: {unexplained}"]
    (paths.RESULTS_DIR / "m3_missing_values.md").write_text("\n".join(lines))

    summary = {
        "rows": int(len(games)),
        "rows_by_season": games["season"].value_counts().sort_index().to_dict(),
        "slot_counts": games["slot"].value_counts().to_dict(),
        "streaming_exclusive_games": int(games["streaming_exclusive"].sum()),
        "unexplained_missing_columns": unexplained,
    }
    (paths.RESULTS_DIR / "m3_summary.json").write_text(json.dumps(summary, indent=2, default=int))
    print("\n".join(lines))
    print(json.dumps(summary, indent=2, default=int))


if __name__ == "__main__":
    main()
