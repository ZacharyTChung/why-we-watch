"""The explanation model (M5) and the prediction model (M6).

attention = season-week effect
          + brand[home team] + brand[away team]          (multi-membership)
          + effects of drama, stakes, slot, buzz, controls
          + noise
brand[team] = market_effect * log(metro population of team) + premium[team]

Why it is built this way:
- Season-week fixed effects: every game in a week has a video of about the
  same age under the same view-counting rules, so only comparisons inside a
  week are fair. The week effect soaks up everything that is shared by the week.
- Multi-membership: a game has two teams, and both brands add to attention.
- Market size never changes within a team, so a free team effect would absorb
  it completely. Splitting brand into (market part) + (premium) and shrinking
  the premium toward zero lets us report both.

Two versions: a Bayesian one in PyMC (main) and a ridge regression (cross-check).
"""

import numpy as np
import pandas as pd

from why_we_watch import teams

RANDOM_SEED = 310
BASELINE_SLOT = "sunday_early"

# Columns built by add_model_columns, used as predictors.
DRAMA_COLUMNS = ["late_swing"]
STAKES_COLUMNS = ["total_playoff_leverage", "total_division_leverage"]
CONTROL_COLUMNS = ["elo_sum", "qb_star_power", "div_game", "games_in_same_window"]
BUZZ_COLUMNS = ["buzz"]


def slot_columns(games):
    return [f"slot_{slot}" for slot in sorted(games["slot"].unique()) if slot != BASELINE_SLOT]


def add_model_columns(games):
    """Game-level predictors built from the two teams' columns."""
    games = games.copy()
    games["elo_sum"] = (games["home_elo_pre"] + games["away_elo_pre"] - 3010) / 100  # 100 Elo points = 1 unit
    games["qb_star_power"] = (games["home_qb_log_views"].fillna(games["home_qb_log_views"].median())
                              + games["away_qb_log_views"].fillna(games["away_qb_log_views"].median())) / 2
    games["buzz"] = (games["home_buzz"] + games["away_buzz"]) / 2
    games["div_game"] = games["div_game"].astype(float)
    for slot in games["slot"].unique():
        games[f"slot_{slot}"] = (games["slot"] == slot).astype(float)
    return games


def team_membership_matrix(games):
    """One column per team: 1 if the team played in the game (home or away)."""
    membership = np.zeros((len(games), len(teams.ALL_TEAMS)))
    team_position = {team_abbr: position for position, team_abbr in enumerate(teams.ALL_TEAMS)}
    for row, (home_team, away_team) in enumerate(zip(games["home_team"], games["away_team"])):
        membership[row, team_position[home_team]] += 1
        membership[row, team_position[away_team]] += 1
    return membership


def team_log_market(markets):
    population = markets.set_index("team")["metro_population_2024"]
    return np.array([np.log(population[team_abbr]) for team_abbr in teams.ALL_TEAMS])


def demean_within_week(values, season_weeks):
    """Subtract each season-week's average. This is exactly what season-week
    fixed effects do in a linear model, written out by hand."""
    frame = pd.DataFrame(values)
    week_means = frame.groupby(np.asarray(season_weeks)).transform("mean")
    return (frame - week_means).to_numpy()


# ---------------------------------------------------------------------------
# Ridge version
# ---------------------------------------------------------------------------

def fit_ridge(games, outcome_column, feature_columns, log_market_by_team, penalty):
    """Least squares with a penalty only on the team premiums.

    Columns of the design: [features..., market, team premiums...]. The market
    column for a game is log market of home + log market of away, matching the
    multi-membership brand. Returns a dict of named coefficients.
    """
    membership = team_membership_matrix(games)
    market_column = membership @ log_market_by_team
    design = np.column_stack([games[feature_columns].to_numpy(dtype=float), market_column, membership])
    design = demean_within_week(design, games["season_week"])
    outcome = demean_within_week(games[outcome_column].to_numpy(dtype=float), games["season_week"]).ravel()

    number_of_plain_columns = len(feature_columns) + 1
    penalty_per_column = np.zeros(design.shape[1])
    penalty_per_column[number_of_plain_columns:] = penalty
    # A tiny penalty on the plain columns keeps the solve stable without changing the answer.
    penalty_per_column[:number_of_plain_columns] = 1e-6

    coefficients = np.linalg.solve(design.T @ design + np.diag(penalty_per_column), design.T @ outcome)
    named = {name: coefficients[position] for position, name in enumerate(feature_columns)}
    named["market"] = coefficients[len(feature_columns)]
    premiums = coefficients[number_of_plain_columns:]
    premiums = premiums - premiums.mean()  # only differences between teams are identified
    named["premium"] = dict(zip(teams.ALL_TEAMS, premiums))
    return named


def predict_ridge(coefficients, games, feature_columns, log_market_by_team):
    """Prediction up to the season-week effect (fine for ranking games within a week)."""
    prediction = np.zeros(len(games))
    for name in feature_columns:
        prediction += coefficients[name] * games[name].to_numpy(dtype=float)
    membership = team_membership_matrix(games)
    brand = coefficients["market"] * log_market_by_team + np.array(
        [coefficients["premium"][team_abbr] for team_abbr in teams.ALL_TEAMS])
    prediction += membership @ brand
    return prediction


def choose_ridge_penalty(games, outcome_column, feature_columns, log_market_by_team,
                         candidate_penalties=(0.3, 1, 3, 10, 30, 100, 300)):
    """Blocked cross-validation: hold out one whole season at a time, so a
    season's weeks are never split between training and testing."""
    errors = {}
    for penalty in candidate_penalties:
        squared_errors = []
        for held_out_season in sorted(games["season"].unique()):
            train = games[games["season"] != held_out_season]
            test = games[games["season"] == held_out_season]
            coefficients = fit_ridge(train, outcome_column, feature_columns, log_market_by_team, penalty)
            predicted = predict_ridge(coefficients, test, feature_columns, log_market_by_team)
            predicted = demean_within_week(predicted, test["season_week"]).ravel()
            actual = demean_within_week(test[outcome_column].to_numpy(dtype=float), test["season_week"]).ravel()
            squared_errors.extend((predicted - actual) ** 2)
        errors[penalty] = float(np.mean(squared_errors))
    best_penalty = min(errors, key=errors.get)
    return best_penalty, errors


def bootstrap_ridge(games, outcome_column, feature_columns, log_market_by_team, penalty,
                    repetitions=500, seed=RANDOM_SEED):
    """Resample whole season-weeks with replacement and refit. Weeks, not games,
    are resampled because games in the same week share the week's conditions."""
    rng = np.random.default_rng(seed)
    week_list = games["season_week"].unique()
    rows_by_week = {week: games.index[games["season_week"] == week] for week in week_list}
    draws = []
    for repetition in range(repetitions):
        chosen_weeks = rng.choice(week_list, size=len(week_list), replace=True)
        pieces = []
        for copy_number, week in enumerate(chosen_weeks):
            piece = games.loc[rows_by_week[week]].copy()
            piece["season_week"] = f"{week}_copy{copy_number}"  # each copy is its own week
            pieces.append(piece)
        resampled = pd.concat(pieces, ignore_index=True)
        draws.append(fit_ridge(resampled, outcome_column, feature_columns, log_market_by_team, penalty))
    return draws


# ---------------------------------------------------------------------------
# PyMC version
# ---------------------------------------------------------------------------

def fit_pymc(games, outcome_column, feature_columns, log_market_by_team, draws=1000, tune=1000, chains=4):
    """Bayesian multi-membership model. Returns the ArviZ InferenceData."""
    import pymc as pm

    week_codes, week_names = pd.factorize(games["season_week"])
    membership = team_membership_matrix(games)
    features = games[feature_columns].to_numpy(dtype=float)
    outcome = games[outcome_column].to_numpy(dtype=float)
    centered_market = log_market_by_team - log_market_by_team.mean()

    coordinates = {"week": list(week_names), "team": teams.ALL_TEAMS, "feature": feature_columns}
    with pm.Model(coords=coordinates):
        week_effect = pm.Normal("week_effect", mu=outcome.mean(), sigma=3 * outcome.std(), dims="week")
        feature_effect = pm.Normal("feature_effect", mu=0, sigma=1, dims="feature")
        market_effect = pm.Normal("market_effect", mu=0, sigma=1)
        premium_spread = pm.HalfNormal("premium_spread", sigma=0.5)
        # Non-centered form: samples much better when the spread is small.
        premium_raw = pm.Normal("premium_raw", mu=0, sigma=1, dims="team")
        premium = pm.Deterministic("premium", premium_raw * premium_spread, dims="team")
        brand = pm.Deterministic("brand", market_effect * centered_market + premium, dims="team")
        noise = pm.HalfNormal("noise", sigma=outcome.std())

        mean_attention = (week_effect[week_codes]
                          + pm.math.dot(membership, brand)
                          + pm.math.dot(features, feature_effect))
        pm.Normal("attention", mu=mean_attention, sigma=noise, observed=outcome)

        trace = pm.sample(draws=draws, tune=tune, chains=chains, random_seed=RANDOM_SEED,
                          progressbar=False, target_accept=0.9)
    return trace
