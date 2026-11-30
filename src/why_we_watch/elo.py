"""A simple Elo rating for team strength, updated one game at a time.

Settings follow the well-known public NFL Elo recipe: K = 20, a home-field
bonus, a margin-of-victory multiplier, and pulling every team one third of the
way back to the mean between seasons. Ratings start in 1999 (the first season in
the nflverse schedule file) so they have settled long before 2021.

No leakage: a game's "pregame" rating only reflects games that finished before it.
"""

import math

import pandas as pd

from why_we_watch import teams

STARTING_RATING = 1505.0
K_FACTOR = 20.0
HOME_FIELD_POINTS = 48.0  # Elo points, roughly 1.7 points on the scoreboard
SHARE_KEPT_BETWEEN_SEASONS = 2.0 / 3.0


def expected_home_win_chance(home_rating, away_rating, is_neutral_site):
    home_bonus = 0.0 if is_neutral_site else HOME_FIELD_POINTS
    rating_gap = home_rating + home_bonus - away_rating
    return 1.0 / (1.0 + 10 ** (-rating_gap / 400.0))


def margin_multiplier(point_margin, winner_rating_gap):
    """Bigger wins move ratings more, but less so when a strong favorite wins big
    (otherwise good teams' ratings would keep inflating)."""
    if point_margin == 0:
        return 1.0
    return math.log(abs(point_margin) + 1.0) * (2.2 / (winner_rating_gap * 0.001 + 2.2))


def run_elo(all_games):
    """Walk through every completed game in kickoff order.

    all_games: nflverse games.csv rows (regular season and playoffs).
    Returns a copy of the completed games with home_elo_pre and away_elo_pre,
    and the dict of ratings after the last game.
    """
    completed = all_games[all_games["result"].notna()].copy()
    completed = completed.sort_values(["gameday", "gametime", "game_id"])

    ratings = {team_abbr: STARTING_RATING for team_abbr in teams.ALL_TEAMS}
    # Old abbreviations from before relocations map to today's franchise.
    old_to_new = {"OAK": "LV", "SD": "LAC", "STL": "LA"}

    current_season = None
    home_pre = []
    away_pre = []
    for game in completed.itertuples():
        if game.season != current_season:
            for team_abbr in ratings:
                ratings[team_abbr] = (SHARE_KEPT_BETWEEN_SEASONS * ratings[team_abbr]
                                      + (1 - SHARE_KEPT_BETWEEN_SEASONS) * STARTING_RATING)
            current_season = game.season

        home_team = old_to_new.get(game.home_team, game.home_team)
        away_team = old_to_new.get(game.away_team, game.away_team)
        home_rating = ratings[home_team]
        away_rating = ratings[away_team]
        home_pre.append(home_rating)
        away_pre.append(away_rating)

        is_neutral_site = game.location == "Neutral"
        home_expected = expected_home_win_chance(home_rating, away_rating, is_neutral_site)
        if game.result > 0:
            home_actual = 1.0
        elif game.result < 0:
            home_actual = 0.0
        else:
            home_actual = 0.5

        home_bonus = 0.0 if is_neutral_site else HOME_FIELD_POINTS
        home_gap = home_rating + home_bonus - away_rating
        winner_rating_gap = home_gap if game.result > 0 else -home_gap
        change = K_FACTOR * margin_multiplier(game.result, winner_rating_gap) * (home_actual - home_expected)
        ratings[home_team] = home_rating + change
        ratings[away_team] = away_rating - change

    completed["home_elo_pre"] = home_pre
    completed["away_elo_pre"] = away_pre
    return completed, ratings


def ratings_before(all_games, season, week):
    """Every team's Elo rating before the given regular season week kicks off.

    Uses only games from earlier weeks (or earlier seasons). If it is week 1 the
    between-season pull toward the mean is applied.
    """
    is_earlier = (all_games["season"] < season) | (
        (all_games["season"] == season) & (all_games["game_type"] == "REG") & (all_games["week"] < week)
    )
    _rated_games, ratings = run_elo(all_games[is_earlier])
    if week == 1 or not ((all_games["season"] == season) & is_earlier).any():
        for team_abbr in ratings:
            ratings[team_abbr] = (SHARE_KEPT_BETWEEN_SEASONS * ratings[team_abbr]
                                  + (1 - SHARE_KEPT_BETWEEN_SEASONS) * STARTING_RATING)
    return ratings
