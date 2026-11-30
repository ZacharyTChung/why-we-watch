"""Simulate the rest of a season many times to measure playoff leverage.

Leverage of a game for a team = P(make playoffs | team wins this game)
                               - P(make playoffs | team loses this game).
Division title leverage is the same with "wins the division" instead.

Before week w: games already played keep their real results; the week-w games
use the betting market's win chance (the best pre-game estimate); later games
use Elo ratings from before week w. Simulated games never end in a tie, which
is rare enough in the NFL (about 1 in 300 games) to ignore.
"""

import math

import numpy as np
import pandas as pd
from scipy.stats import norm

from why_we_watch import elo, seeding

NUMBER_OF_SIMULATIONS = 20_000
RANDOM_SEED = 2026


# ---------------------------------------------------------------------------
# Win chance for the game being scored
# ---------------------------------------------------------------------------

def american_odds_to_chance(odds):
    """-150 means bet 150 to win 100 (chance 0.6); +130 means bet 100 to win 130."""
    if odds < 0:
        return -odds / (-odds + 100.0)
    return 100.0 / (odds + 100.0)


def moneyline_home_chance(home_moneyline, away_moneyline):
    """The two implied chances add up to more than 1 (the bookmaker's margin).
    Dividing by their sum removes the margin."""
    home_implied = american_odds_to_chance(home_moneyline)
    away_implied = american_odds_to_chance(away_moneyline)
    return home_implied / (home_implied + away_implied)


def fit_spread_sigma(all_games, before_season):
    """Standard deviation of (actual margin - spread) on games before `before_season`.

    spread_line is positive when the home team is favored, so the home team's
    expected margin equals spread_line.
    """
    history = all_games[(all_games["season"] < before_season)
                        & all_games["result"].notna() & all_games["spread_line"].notna()]
    misses = history["result"] - history["spread_line"]
    return float(misses.std())


def spread_home_chance(spread_line, sigma):
    """Margin ~ Normal(spread_line, sigma), so P(home wins) = P(margin > 0)."""
    return float(norm.cdf(spread_line / sigma))


def market_home_chance(game, sigma):
    """Moneyline first, then spread. Returns (chance, which source was used)."""
    if pd.notna(game["home_moneyline"]) and pd.notna(game["away_moneyline"]):
        return moneyline_home_chance(game["home_moneyline"], game["away_moneyline"]), "moneyline"
    if pd.notna(game["spread_line"]):
        return spread_home_chance(game["spread_line"], sigma), "spread"
    return None, "none"


# ---------------------------------------------------------------------------
# The simulation
# ---------------------------------------------------------------------------

def home_result_value(point_margin):
    if point_margin > 0:
        return 1.0
    if point_margin < 0:
        return 0.0
    return 0.5


def simulate_week(season_games, week, ratings, sigma, number_of_simulations=NUMBER_OF_SIMULATIONS,
                  random_seed=RANDOM_SEED):
    """Leverage for every game in one regular season week.

    season_games: that season's regular season rows from games.csv.
    ratings: Elo ratings before this week.
    Returns one row per game in the week.
    """
    rng = np.random.default_rng(random_seed + int(season_games["season"].iloc[0]) * 100 + week)

    already_played = season_games[(season_games["week"] < week) & season_games["result"].notna()]
    to_simulate = season_games[~season_games.index.isin(already_played.index)].reset_index(drop=True)

    base_record = seeding.record_from_games(
        already_played["home_team"], already_played["away_team"],
        [home_result_value(margin) for margin in already_played["result"]],
    )

    # Win chance for every game still to be played.
    home_chances = []
    for game in to_simulate.to_dict("records"):
        market_chance, _source = market_home_chance(game, sigma)
        if game["week"] == week and market_chance is not None:
            home_chances.append(market_chance)
        else:
            home_chances.append(elo.expected_home_win_chance(
                ratings[game["home_team"]], ratings[game["away_team"]], game["location"] == "Neutral"))
    home_chances = np.array(home_chances)

    # One row per simulation, one column per remaining game: True means the home team won.
    home_won = rng.random((number_of_simulations, len(to_simulate))) < home_chances

    home_index = np.array([seeding.TEAM_INDEX[team] for team in to_simulate["home_team"]])
    away_index = np.array([seeding.TEAM_INDEX[team] for team in to_simulate["away_team"]])

    made_playoffs, won_division = run_seasons(base_record, home_index, away_index, home_won, rng)

    return leverage_for_week(to_simulate, week, home_won, home_index, away_index,
                             home_chances, made_playoffs, won_division)


def run_seasons(base_record, home_index, away_index, home_won, rng):
    """Seed every simulated season. Returns two (simulations x 32) boolean tables."""
    number_of_simulations = home_won.shape[0]
    made_playoffs = np.zeros((number_of_simulations, seeding.NUMBER_OF_TEAMS), dtype=bool)
    won_division = np.zeros((number_of_simulations, seeding.NUMBER_OF_TEAMS), dtype=bool)

    games_table = base_record.games.copy()
    np.add.at(games_table, (home_index, away_index), 1)
    np.add.at(games_table, (away_index, home_index), 1)

    for simulation in range(number_of_simulations):
        wins_table = base_record.wins.copy()
        winners = np.where(home_won[simulation], home_index, away_index)
        losers = np.where(home_won[simulation], away_index, home_index)
        np.add.at(wins_table, (winners, losers), 1)
        record = seeding.SeasonRecord(wins_table, base_record.ties, games_table)
        playoff_teams, division_winners = seeding.playoff_teams_fast(record, rng)
        made_playoffs[simulation, playoff_teams] = True
        won_division[simulation, division_winners] = True
    return made_playoffs, won_division


def conditional_difference(outcome, team_won):
    """P(outcome | won) - P(outcome | lost). Returns NaN when one side never happens."""
    if team_won.all() or not team_won.any():
        return float("nan")
    return float(outcome[team_won].mean() - outcome[~team_won].mean())


def leverage_for_week(to_simulate, week, home_won, home_index, away_index, home_chances,
                      made_playoffs, won_division):
    rows = []
    for column, game in enumerate(to_simulate.to_dict("records")):
        if game["week"] != week:
            continue
        home_team_won = home_won[:, column]
        home = home_index[column]
        away = away_index[column]
        rows.append({
            "game_id": game["game_id"],
            "sim_home_win_chance": float(home_chances[column]),
            "home_playoff_odds": float(made_playoffs[:, home].mean()),
            "away_playoff_odds": float(made_playoffs[:, away].mean()),
            "home_playoff_leverage": conditional_difference(made_playoffs[:, home], home_team_won),
            "away_playoff_leverage": conditional_difference(made_playoffs[:, away], ~home_team_won),
            "home_division_leverage": conditional_difference(won_division[:, home], home_team_won),
            "away_division_leverage": conditional_difference(won_division[:, away], ~home_team_won),
        })
    return pd.DataFrame(rows)
