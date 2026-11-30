import numpy as np
import pandas as pd
import pytest

from why_we_watch import models, teams


def synthetic_games(seed=1, number_of_weeks=60, true_drama=0.4, true_market=0.3):
    """Fake games where we know the true effects, including big week-to-week
    shifts like the ones video age and YouTube's counting change cause."""
    rng = np.random.default_rng(seed)
    log_market = rng.normal(15, 0.7, len(teams.ALL_TEAMS))
    premium = rng.normal(0, 0.3, len(teams.ALL_TEAMS))
    rows = []
    for week in range(number_of_weeks):
        week_shift = rng.normal(0, 3)  # huge compared with the effects we want
        order = rng.permutation(len(teams.ALL_TEAMS))
        for game in range(16):
            home, away = order[2 * game], order[2 * game + 1]
            late_swing = rng.gamma(2, 0.5)
            brand = (true_market * (log_market[home] + log_market[away]) + premium[home] + premium[away])
            rows.append({
                "season": 2021 + week // 20,
                "season_week": f"w{week:03d}",
                "home_team": teams.ALL_TEAMS[home],
                "away_team": teams.ALL_TEAMS[away],
                "late_swing": late_swing,
                "attention": week_shift + brand + true_drama * late_swing + rng.normal(0, 0.2),
            })
    return pd.DataFrame(rows), log_market, premium


def test_ridge_recovers_known_effects():
    games, log_market, premium = synthetic_games()
    fitted = models.fit_ridge(games, "attention", ["late_swing"], log_market, penalty=1.0)
    assert fitted["late_swing"] == pytest.approx(0.4, abs=0.03)
    assert fitted["market"] == pytest.approx(0.3, abs=0.1)
    estimated = np.array([fitted["premium"][team] for team in teams.ALL_TEAMS])
    assert np.corrcoef(estimated, premium)[0, 1] > 0.8


def test_week_shifts_cannot_fake_an_effect():
    """No view-count comparison crosses season-weeks: adding any amount to every
    game in one week must leave every estimate unchanged."""
    games, log_market, _premium = synthetic_games(seed=2)
    before = models.fit_ridge(games, "attention", ["late_swing"], log_market, penalty=1.0)
    shifted = games.copy()
    shifted.loc[shifted["season_week"] == "w010", "attention"] += 1000
    after = models.fit_ridge(shifted, "attention", ["late_swing"], log_market, penalty=1.0)
    assert after["late_swing"] == pytest.approx(before["late_swing"], abs=1e-8)
    assert after["market"] == pytest.approx(before["market"], abs=1e-8)


def test_week_shift_correlated_with_drama_is_absorbed():
    """If dramatic games happened to fall in weeks with older videos (more views),
    a model without week effects would see a fake drama effect."""
    games, log_market, _premium = synthetic_games(seed=3, true_drama=0.0)
    week_drama = games.groupby("season_week")["late_swing"].transform("mean")
    games["attention"] += 5 * week_drama  # week-level confounding only
    fitted = models.fit_ridge(games, "attention", ["late_swing"], log_market, penalty=1.0)
    assert abs(fitted["late_swing"]) < 0.05


def test_demean_within_week():
    values = np.array([[1.0], [3.0], [10.0], [20.0]])
    demeaned = models.demean_within_week(values, ["a", "a", "b", "b"])
    assert demeaned.ravel().tolist() == [-1.0, 1.0, -5.0, 5.0]


def test_membership_counts_both_teams():
    games = pd.DataFrame({"home_team": ["KC", "DAL"], "away_team": ["BUF", "KC"]})
    membership = models.team_membership_matrix(games)
    kc = teams.ALL_TEAMS.index("KC")
    assert membership[:, kc].tolist() == [1, 1]
    assert membership.sum(axis=1).tolist() == [2, 2]
