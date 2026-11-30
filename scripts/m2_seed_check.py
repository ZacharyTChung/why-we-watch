"""M2 check: seed the real 2021-2025 final standings and compare with the real seeds.

Also summarizes the leverage table once scripts/m2_leverage.py has run, and
records why the nflseedR comparison was or was not done.
"""

import json
import shutil

import numpy as np
import pandas as pd

from why_we_watch import paths, seeding


def season_record(all_games, season):
    regular_season = all_games[(all_games["season"] == season) & (all_games["game_type"] == "REG")]
    home_results = []
    for margin in regular_season["result"]:
        home_results.append(1.0 if margin > 0 else 0.0 if margin < 0 else 0.5)
    return seeding.record_from_games(regular_season["home_team"], regular_season["away_team"], home_results)


def main():
    all_games = pd.read_csv(paths.NFLVERSE_DIR / "games.csv")
    real_seeds = pd.read_csv(paths.REFERENCE_DIR / "playoff_seeds.csv", comment="#")

    lines = ["# M2 seed check", "",
             "The seeding code (`src/why_we_watch/seeding.py`) run on each season's real final results, "
             "compared with the real playoff seeds. Written by `scripts/m2_seed_check.py`.", "",
             "| Season | Conf | Our seeds 1-7 | Real seeds 1-7 | Match |", "|---|---|---|---|---|"]
    matches = 0
    checks = 0
    for season in range(2021, 2026):
        our_seeds, _winners = seeding.seed_league(season_record(all_games, season))
        for conference_name in ["AFC", "NFC"]:
            real = real_seeds[(real_seeds["season"] == season) & (real_seeds["conference"] == conference_name)]
            real_order = list(real.sort_values("seed")["team"])
            is_match = our_seeds[conference_name] == real_order
            matches += int(is_match)
            checks += 1
            lines.append(f"| {season} | {conference_name} | {' '.join(our_seeds[conference_name])} | "
                         f"{' '.join(real_order)} | {'yes' if is_match else '**NO**'} |")
    lines += ["", f"**{matches} of {checks} conference seedings reproduced exactly.**", ""]

    if shutil.which("Rscript") is None:
        nflseedr_note = ("Skipped: R is not installed on this machine, so nflseedR could not be run. "
                         "The simulator is instead checked by the exact seed reproduction above and by unit "
                         "tests of each tiebreaker step.")
    else:
        nflseedr_note = "R is available but the comparison script has not been written yet."
    lines += ["## nflseedR comparison", "", nflseedr_note, ""]

    summary = {"seed_matches": matches, "seed_checks": checks, "nflseedr": nflseedr_note}

    leverage_path = paths.PROCESSED_DIR / "leverage.parquet"
    if leverage_path.exists():
        leverage = pd.read_parquet(leverage_path)
        team_rows = pd.concat([
            leverage[["season", "week", "home_playoff_leverage"]].rename(columns={"home_playoff_leverage": "leverage"}),
            leverage[["season", "week", "away_playoff_leverage"]].rename(columns={"away_playoff_leverage": "leverage"}),
        ])
        by_week = team_rows.groupby("week")["leverage"].agg(["mean", "max"]).round(3)
        lines += ["## Playoff leverage by week (all seasons, one row per team-game)", "",
                  "Leverage = P(make playoffs | win) - P(make playoffs | lose), from 20,000 simulations "
                  "before each week.", "", "| Week | Mean | Max |", "|---|---|---|"]
        for week, row in by_week.iterrows():
            lines.append(f"| {week} | {row['mean']:.3f} | {row['max']:.3f} |")
        missing = int(team_rows["leverage"].isna().sum())
        lines += ["", f"Team-games where leverage is undefined (a side never happened in 20,000 runs): {missing}. "
                  "These are set to 0 in the games table, because a team that is certain of its fate "
                  "has nothing at stake.", ""]
        summary["leverage_rows"] = int(len(leverage))
        summary["leverage_mean_by_week"] = by_week["mean"].to_dict()
        summary["leverage_undefined_team_games"] = missing

    (paths.RESULTS_DIR / "m2_seed_check.md").write_text("\n".join(lines))
    (paths.RESULTS_DIR / "m2_summary.json").write_text(json.dumps(summary, indent=2, default=float))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
