import numpy as np
import pandas as pd
import pytest

from why_we_watch import elo, paths, simulate


def test_moneyline_margin_removed():
    # -150 / +130 imply 0.600 and 0.435, adding to 1.035 (the bookmaker's cut).
    home_chance = simulate.moneyline_home_chance(-150, 130)
    away_chance = simulate.moneyline_home_chance(130, -150)
    assert home_chance + away_chance == pytest.approx(1.0)
    assert home_chance == pytest.approx(0.6 / (0.6 + 100 / 230))


def test_pick_em_spread_is_coin_flip():
    assert simulate.spread_home_chance(0.0, 13.3) == pytest.approx(0.5)
    assert simulate.spread_home_chance(7.0, 13.3) > 0.65


def test_spread_sigma_only_uses_earlier_seasons():
    games = pd.read_csv(paths.NFLVERSE_DIR / "games.csv")
    sigma_before_2021 = simulate.fit_spread_sigma(games, 2021)
    changed = games.copy()
    changed.loc[changed["season"] >= 2021, "result"] = 100  # absurd future results
    assert simulate.fit_spread_sigma(changed, 2021) == sigma_before_2021
    assert 12 < sigma_before_2021 < 15


def test_elo_neutral_site_has_no_home_bonus():
    assert elo.expected_home_win_chance(1500, 1500, is_neutral_site=True) == pytest.approx(0.5)
    assert elo.expected_home_win_chance(1500, 1500, is_neutral_site=False) > 0.55


def test_elo_pregame_ratings_ignore_the_game_itself():
    games = pd.DataFrame([
        {"game_id": "g1", "season": 2021, "game_type": "REG", "week": 1, "gameday": "2021-09-12",
         "gametime": "13:00", "home_team": "BUF", "away_team": "MIA", "result": 30, "location": "Home"},
        {"game_id": "g2", "season": 2021, "game_type": "REG", "week": 2, "gameday": "2021-09-19",
         "gametime": "13:00", "home_team": "BUF", "away_team": "NYJ", "result": 3, "location": "Home"},
    ])
    rated, _ratings = elo.run_elo(games)
    first_game = rated[rated["game_id"] == "g1"].iloc[0]
    second_game = rated[rated["game_id"] == "g2"].iloc[0]
    assert first_game["home_elo_pre"] == pytest.approx(elo.STARTING_RATING)
    assert second_game["home_elo_pre"] > elo.STARTING_RATING  # learned from the week 1 win only


def test_leverage_is_difference_of_conditional_rates():
    made_playoffs = np.array([True, True, False, False, True, False])
    team_won = np.array([True, True, True, False, False, False])
    # P(playoffs | won) = 2/3, P(playoffs | lost) = 1/3
    assert simulate.conditional_difference(made_playoffs, team_won) == pytest.approx(1 / 3)
    assert np.isnan(simulate.conditional_difference(made_playoffs, np.ones(6, dtype=bool)))
