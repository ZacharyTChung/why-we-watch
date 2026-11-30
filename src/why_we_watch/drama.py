"""How exciting a game was, from nflverse play-by-play win probabilities.

measure_drama is the reference code from the earlier must-watch alert
backtest (CLAUDE.md section 9), kept as written. count_lead_changes adds the
one game-quality measure the spec asks for that it did not have.
These are only known after the game, so they are never used to predict attention.
"""

import numpy as np
import pandas as pd

FINISH_STARTS_AT_SECONDS_LEFT = 300  # 5:00 left in the 4th quarter


def measure_drama(game_plays):
    """game_plays: one game's play-by-play rows, sorted by order_sequence."""
    plays = game_plays.dropna(subset=["vegas_home_wp", "game_seconds_remaining", "qtr"])
    home_win_chance = plays["vegas_home_wp"].to_numpy(dtype=float)
    quarter = plays["qtr"].to_numpy(dtype=float)
    seconds_left = plays["game_seconds_remaining"].to_numpy(dtype=float)
    final_margin = plays["total_home_score"].iloc[-1] - plays["total_away_score"].iloc[-1]

    # After the last play, the home team's win chance becomes the actual result.
    final_result = 1.0 if final_margin > 0 else 0.0 if final_margin < 0 else 0.5
    chance_after_each_play = np.append(home_win_chance[1:], final_result)
    swing_per_play = np.abs(chance_after_each_play - home_win_chance)

    # The finish is the last 5:00 of the 4th quarter plus any overtime.
    in_finish = ((quarter == 4) & (seconds_left <= FINISH_STARTS_AT_SECONDS_LEFT)) | (quarter >= 5)

    # Count how many times the favorite changed during the finish.
    finish_chances = np.append(home_win_chance[in_finish], final_result)
    favored_side = np.sign(finish_chances - 0.5)
    favored_side = favored_side[favored_side != 0]
    late_favorite_flips = int(np.sum(favored_side[1:] != favored_side[:-1])) if len(favored_side) > 1 else 0

    return {
        "late_swing": float(swing_per_play[in_finish].sum()),
        "total_swing": float(swing_per_play.sum()),
        "late_favorite_flips": late_favorite_flips,
        "went_to_overtime": bool((quarter >= 5).any()),
        "final_margin": abs(float(final_margin)),
    }


def count_lead_changes(game_plays):
    """Times the team in front on the scoreboard changed.

    A tie score is not a lead, so going ahead -> tied -> behind counts as one change.
    """
    scores = game_plays.dropna(subset=["total_home_score", "total_away_score"])
    home_lead = (scores["total_home_score"] - scores["total_away_score"]).to_numpy(dtype=float)
    leader = np.sign(home_lead)
    leader = leader[leader != 0]
    if len(leader) < 2:
        return 0
    return int(np.sum(leader[1:] != leader[:-1]))


def drama_for_season(play_by_play):
    """One row of drama measures per regular season game in a season's play-by-play."""
    regular_season = play_by_play[play_by_play["season_type"] == "REG"]
    rows = []
    for game_id, game_plays in regular_season.groupby("game_id"):
        game_plays = game_plays.sort_values("order_sequence")
        measures = measure_drama(game_plays)
        measures["lead_changes"] = count_lead_changes(game_plays)
        measures["game_id"] = game_id
        rows.append(measures)
    return pd.DataFrame(rows)
