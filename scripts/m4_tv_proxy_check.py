"""M4: do highlight views and Wikipedia lift track real TV audiences?

Zach fills data/reference/tv_audiences.csv (game_id, viewers_millions,
source_url) from public ratings reports. Until it has at least 40 games this
script writes a "pending" note. Nielsen changed its method for 2025, so raw TV
numbers are only compared within a season, never across seasons.
"""

import json

import pandas as pd
from scipy.stats import spearmanr

from why_we_watch import paths

MINIMUM_GAMES = 40
MINIMUM_GAMES_PER_SEASON = 8
PROXIES = {
    "log_highlight_views": "YouTube highlight views (log)",
    "wiki_lift": "Wikipedia lift (two-day, main)",
    "wiki_lift_one_day": "Wikipedia lift (day after only)",
    "wiki_log_views": "Wikipedia views, two-day level (log)",
}


def main():
    tv = pd.read_csv(paths.REFERENCE_DIR / "tv_audiences.csv", comment="#")
    if "like_for_like" not in tv.columns:
        tv["like_for_like"] = True
    games = pd.read_parquet(paths.PROCESSED_DIR / "games_table.parquet")
    merged = tv.merge(games, on="game_id", how="inner")
    unknown_ids = sorted(set(tv["game_id"]) - set(games["game_id"]))

    summary = {"status": "pending", "games_entered": int(len(tv)), "games_matched": int(len(merged)),
               "unknown_game_ids": unknown_ids, "by_season": []}
    lines = ["# M4: do the attention proxies track TV audiences?", ""]

    if len(merged) < MINIMUM_GAMES:
        lines += [f"**Pending.** data/reference/tv_audiences.csv has {len(merged)} usable games; "
                  f"the analysis needs at least {MINIMUM_GAMES}. Add national-window games "
                  "(game_id, viewers_millions, source_url) and rerun this script.", ""]
    else:
        summary["status"] = "done"
        all_rows = merged
        merged = merged[merged["like_for_like"]]
        lines += [f"{len(all_rows)} games have a sourced TV audience; {len(merged)} are like-for-like "
                  "full audiences and are used below. The partial ones (one network of a doubleheader, "
                  "or TV-only without streaming) are only in the robustness row.", ""]
        lines += ["Spearman rank correlation between TV viewers and each proxy, within each season "
                  "(Nielsen's 2025 method change means seasons are never pooled on raw numbers).", "",
                  "| Season | Games | " + " | ".join(PROXIES.values()) + " |",
                  "|---|---|" + "---|" * len(PROXIES)]
        for season, season_rows in merged.groupby("season"):
            if len(season_rows) < MINIMUM_GAMES_PER_SEASON:
                continue
            row = {"season": int(season), "games": int(len(season_rows))}
            cells = []
            for column in PROXIES:
                usable = season_rows.dropna(subset=[column])
                if len(usable) < MINIMUM_GAMES_PER_SEASON:
                    row[column] = None
                    cells.append("n/a")
                    continue
                correlation, p_value = spearmanr(usable["viewers_millions"], usable[column])
                row[column] = float(correlation)
                row[column + "_p"] = float(p_value)
                cells.append(f"{correlation:.2f} (p={p_value:.2f})")
            summary["by_season"].append(row)
            lines.append(f"| {season} | {len(season_rows)} | " + " | ".join(cells) + " |")
        # Robustness: include the partial audiences too.
        for season, season_rows in all_rows.groupby("season"):
            cells = []
            for column in PROXIES:
                usable = season_rows.dropna(subset=[column])
                if len(usable) < MINIMUM_GAMES_PER_SEASON:
                    cells.append("n/a")
                    continue
                correlation, p_value = spearmanr(usable["viewers_millions"], usable[column])
                summary.setdefault("robustness_all_rows", {})[column] = float(correlation)
                cells.append(f"{correlation:.2f} (p={p_value:.2f})")
            lines.append(f"| {season}, incl. partial | {len(season_rows)} | " + " | ".join(cells) + " |")
    if unknown_ids:
        lines += ["", "game_ids in the CSV that are not in the games table: " + ", ".join(unknown_ids)]

    (paths.RESULTS_DIR / "m4_proxy_check.md").write_text("\n".join(lines))
    (paths.RESULTS_DIR / "m4_summary.json").write_text(json.dumps(summary, indent=2))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
