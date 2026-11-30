import pandas as pd
import pytest

from why_we_watch.drama import count_lead_changes, measure_drama


def make_plays(rows):
    """rows: (qtr, seconds_left, home_wp, home_score, away_score)."""
    plays = pd.DataFrame(rows, columns=["qtr", "game_seconds_remaining", "vegas_home_wp",
                                        "total_home_score", "total_away_score"])
    plays["order_sequence"] = range(len(plays))
    return plays


def test_blowout_has_no_late_drama():
    plays = make_plays([
        (1, 3600, 0.60, 0, 0),
        (2, 1800, 0.90, 21, 0),
        (4, 200, 0.99, 35, 3),
        (4, 30, 1.00, 35, 3),
    ])
    drama = measure_drama(plays)
    assert drama["late_swing"] == pytest.approx(0.01)  # 0.99 -> 1.00, then 1.00 -> final 1.0
    assert drama["late_favorite_flips"] == 0
    assert drama["final_margin"] == 32
    assert drama["went_to_overtime"] is False


def test_late_comeback_counts_swing_and_flip():
    plays = make_plays([
        (1, 3600, 0.50, 0, 0),
        (4, 250, 0.20, 10, 17),   # home trailing late
        (4, 20, 0.70, 17, 17),    # home ties it and is now favored
        (4, 2, 0.95, 20, 17),     # field goal
    ])
    drama = measure_drama(plays)
    # Swings in the finish: 0.20->0.70, 0.70->0.95, 0.95->1.0 (final)
    assert drama["late_swing"] == pytest.approx(0.50 + 0.25 + 0.05)
    assert drama["total_swing"] == pytest.approx(0.30 + 0.80)
    assert drama["late_favorite_flips"] == 1


def test_overtime_counts_as_finish_and_tie_result_is_half():
    plays = make_plays([
        (4, 100, 0.40, 20, 20),
        (5, 500, 0.55, 20, 20),
        (5, 0, 0.50, 20, 20),
    ])
    drama = measure_drama(plays)
    assert drama["went_to_overtime"] is True
    assert drama["final_margin"] == 0
    # 0.40->0.55, 0.55->0.50, 0.50->0.5 final
    assert drama["late_swing"] == pytest.approx(0.20)


def test_rows_missing_win_chance_are_skipped():
    plays = make_plays([
        (1, 3600, 0.5, 0, 0),
        (2, 1800, None, 7, 0),
        (4, 10, 0.9, 7, 0),
    ])
    assert measure_drama(plays)["total_swing"] == pytest.approx(0.4 + 0.1)


def test_lead_changes_ignore_tied_scores():
    plays = make_plays([
        (1, 3600, 0.5, 0, 0),
        (1, 3000, 0.6, 7, 0),    # home leads
        (2, 2000, 0.5, 7, 7),    # tied, not a lead
        (3, 1000, 0.3, 7, 14),   # away leads: change 1
        (4, 100, 0.8, 21, 14),   # home leads: change 2
    ])
    assert count_lead_changes(plays) == 2
