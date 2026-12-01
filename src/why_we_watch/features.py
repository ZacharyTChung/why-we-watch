"""Build the one-row-per-game table (M3).

Columns fall into groups that matter for leakage:
- known before kickoff: teams, Elo, records, market, star power, stakes,
  slot, streaming flag, pre-game buzz
- known only after the game: drama measures, and the outcomes (highlight
  views, Wikipedia lift)
docs/data_dictionary.md lists every column and which group it is in.
"""

import numpy as np
import pandas as pd

from why_we_watch import drama, elo, match_videos, paths

BASELINE_DAYS = 28
BUZZ_DAYS = 3

# Neutral-site games that were not international: moved for a hurricane
# (2021, Packers-Saints in Jacksonville) and a snowstorm (2022, Browns-Bills in Detroit).
DOMESTIC_NEUTRAL_GAMES = {"2021_01_GB_NO", "2022_11_CLE_BUF"}

SLOT_NAMES = ["thursday_night", "sunday_early", "sunday_late", "sunday_night", "monday_night",
              "international", "holiday", "saturday", "other"]


# ---------------------------------------------------------------------------
# When it aired
# ---------------------------------------------------------------------------

def thanksgiving(year):
    """Fourth Thursday of November."""
    first_of_november = pd.Timestamp(year=year, month=11, day=1)
    days_until_thursday = (3 - first_of_november.weekday()) % 7
    return first_of_november + pd.Timedelta(days=days_until_thursday + 21)


def is_holiday(game_day):
    turkey_day = thanksgiving(game_day.year)
    black_friday = turkey_day + pd.Timedelta(days=1)
    christmas = pd.Timestamp(year=game_day.year, month=12, day=25)
    return game_day in (turkey_day, black_friday, christmas)


def time_slot(game_id, gameday, gametime, location):
    """Slot from US Eastern kickoff time. International and holiday come first
    because a London 9:30am game is not really "Sunday early"."""
    game_day = pd.Timestamp(gameday)
    kickoff_hour = int(gametime.split(":")[0])
    if location == "Neutral" and game_id not in DOMESTIC_NEUTRAL_GAMES:
        return "international"
    if is_holiday(game_day):
        return "holiday"
    weekday = game_day.day_name()
    if weekday == "Thursday" and kickoff_hour >= 19:
        return "thursday_night"
    if weekday == "Sunday":
        if kickoff_hour < 15:
            return "sunday_early"
        if kickoff_hour < 19:
            return "sunday_late"
        return "sunday_night"
    if weekday == "Monday":
        return "monday_night"
    if weekday == "Saturday":
        return "saturday"
    return "other"


def count_games_in_same_window(games):
    """Games (including this one) kicking off within an hour of this one, same day."""
    counts = []
    for game in games.itertuples():
        same_day = games[games["gameday"] == game.gameday]
        gap = (same_day["kickoff_utc"] - game.kickoff_utc).abs()
        counts.append(int((gap < pd.Timedelta(minutes=60)).sum()))
    return counts


# ---------------------------------------------------------------------------
# Who played
# ---------------------------------------------------------------------------

def records_going_in(games):
    """Wins, losses, ties and win percentage for both teams before each game."""
    rows = []
    for season, season_games in games.groupby("season"):
        record = {}  # team -> [wins, losses, ties]
        for game in season_games.sort_values("kickoff_utc").itertuples():
            home_record = record.setdefault(game.home_team, [0, 0, 0])
            away_record = record.setdefault(game.away_team, [0, 0, 0])
            rows.append({
                "game_id": game.game_id,
                "home_wins_before": home_record[0], "home_losses_before": home_record[1],
                "home_ties_before": home_record[2],
                "away_wins_before": away_record[0], "away_losses_before": away_record[1],
                "away_ties_before": away_record[2],
            })
            if game.result > 0:
                home_record[0] += 1
                away_record[1] += 1
            elif game.result < 0:
                home_record[1] += 1
                away_record[0] += 1
            else:
                home_record[2] += 1
                away_record[2] += 1
    records = pd.DataFrame(rows)
    for side in ["home", "away"]:
        played = records[f"{side}_wins_before"] + records[f"{side}_losses_before"] + records[f"{side}_ties_before"]
        points = records[f"{side}_wins_before"] + 0.5 * records[f"{side}_ties_before"]
        # Before a team's first game there is no record; 0.5 is the neutral value.
        records[f"{side}_win_pct_before"] = np.where(played > 0, points / played.where(played > 0, 1), 0.5)
    return records


# ---------------------------------------------------------------------------
# Wikipedia: pre-game buzz (before kickoff) and lift (after the game)
# ---------------------------------------------------------------------------

def team_game_days(games):
    """For each team, the set of UTC dates touched by its games: the game day and
    the day after (night games end after midnight UTC, and the post-game spike
    lands on the next UTC day)."""
    game_days = {}
    for game in games.itertuples():
        game_day = pd.Timestamp(game.gameday)
        for team_abbr in (game.home_team, game.away_team):
            days = game_days.setdefault(team_abbr, set())
            days.add(game_day)
            days.add(game_day + pd.Timedelta(days=1))
    return game_days


def pre_kickoff_windows(gameday):
    """The dates used by the pre-kickoff Wikipedia features for a game on `gameday`.

    Wikipedia days are UTC. The day before gameday ends at 00:00 UTC on gameday,
    which is 7 or 8pm Eastern the evening before, earlier than any kickoff.
    """
    game_day = pd.Timestamp(gameday)
    baseline_days = pd.date_range(game_day - pd.Timedelta(days=BASELINE_DAYS), game_day - pd.Timedelta(days=1))
    buzz_days = pd.date_range(game_day - pd.Timedelta(days=BUZZ_DAYS), game_day - pd.Timedelta(days=1))
    return baseline_days, buzz_days


def wikipedia_features(games, team_views):
    """Baseline, buzz and next-day views for both teams in every game."""
    game_days = team_game_days(games)
    rows = []
    for game in games.itertuples():
        baseline_days, buzz_days = pre_kickoff_windows(game.gameday)
        day_after = pd.Timestamp(game.gameday) + pd.Timedelta(days=1)
        row = {"game_id": game.game_id}
        for side, team_abbr in (("home", game.home_team), ("away", game.away_team)):
            views = team_views[team_abbr]
            quiet_days = [day for day in baseline_days if day not in game_days[team_abbr]]
            baseline = float(views.reindex(quiet_days).median())
            buzz_mean = float(views.reindex(buzz_days).mean())
            views_after = float(views.get(day_after, np.nan))
            views_game_day = float(views.get(pd.Timestamp(game.gameday), np.nan))
            row[f"{side}_wiki_baseline"] = baseline
            row[f"{side}_buzz"] = np.log(buzz_mean + 1) - np.log(baseline + 1)
            # Main outcome: the average of game day and the day after (UTC).
            # Wikipedia days are UTC, so a night game's live finish falls on the
            # next UTC day while an afternoon game's falls on game day. Using
            # both days counts the finish for every slot alike. One day alone
            # would let the finish count only for night games, which biases
            # drama and slot effects.
            two_day_views = (views_game_day + views_after) / 2
            row[f"{side}_wiki_views_game_day"] = views_game_day
            row[f"{side}_wiki_views_day_after"] = views_after
            row[f"{side}_wiki_lift"] = np.log(two_day_views + 1) - np.log(baseline + 1)
            # Robustness check: the day after only.
            row[f"{side}_wiki_lift_one_day"] = np.log(views_after + 1) - np.log(baseline + 1)
            row[f"{side}_wiki_two_day_views"] = two_day_views
            # Excess: extra views per day above the team's normal, in raw counts.
            row[f"{side}_wiki_excess_views"] = two_day_views - baseline
        rows.append(row)
    wiki = pd.DataFrame(rows)
    wiki["wiki_lift"] = (wiki["home_wiki_lift"] + wiki["away_wiki_lift"]) / 2
    wiki["wiki_lift_one_day"] = (wiki["home_wiki_lift_one_day"] + wiki["away_wiki_lift_one_day"]) / 2

    # Raw views: both teams' two-day views added together (a level, brand included).
    wiki["wiki_views_total"] = wiki["home_wiki_two_day_views"] + wiki["away_wiki_two_day_views"]
    wiki["wiki_log_views"] = np.log(wiki["wiki_views_total"] + 1)

    # Excess views: both teams' extra views above their baselines, in counts.
    # A big brand's game adds more extra readers than a small brand's game with
    # the same percentage surge, so brand stays in this measure, while each
    # team's everyday traffic (which is not about this game) is taken out.
    wiki["wiki_excess_views"] = wiki["home_wiki_excess_views"] + wiki["away_wiki_excess_views"]
    wiki["wiki_excess"] = excess_transform(wiki["wiki_excess_views"])
    return wiki


# Scale for the excess transform: about the median daily baseline of a team (2,136 views), measured
# over every team-game in 2021-2026 (a pre-kickoff quantity, so no outcome data).
# Fixed here so the transform never changes between runs or between training
# and test data. tests/test_features.py checks it against the data.
EXCESS_SCALE_VIEWS = 2100.0


def excess_transform(excess_views):
    """asinh(excess / scale).

    Excess can be negative (a game nobody cared about, a quiet week), so a log
    cannot be used. asinh behaves like a straight line near zero and like a
    log for large values: asinh(z) is about log(2z) when z is big, and
    asinh(-z) = -asinh(z). Dividing by a typical baseline first sets where the
    switch from "straight line" to "log" happens: excesses smaller than about
    one normal day of views are treated almost linearly, and bigger ones on a
    log scale, so one blockbuster game can't dominate the fit.
    """
    return np.arcsinh(np.asarray(excess_views, dtype=float) / EXCESS_SCALE_VIEWS)


# ---------------------------------------------------------------------------
# The full table
# ---------------------------------------------------------------------------

def fix_qb_names(games):
    """Apply the hand-checked typo fixes in data/reference/qb_name_fixes.csv."""
    fixes = pd.read_csv(paths.REFERENCE_DIR / "qb_name_fixes.csv", comment="#")
    games = games.copy()
    for fix in fixes.itertuples():
        is_this_game = (games["game_id"] == fix.game_id) & (games[fix.column] == fix.wrong_name)
        games.loc[is_this_game, fix.column] = fix.correct_name
    return games


def load_completed_regular_season(all_games):
    is_ours = all_games["season"].isin(paths.SEASONS) & (all_games["game_type"] == "REG")
    games = fix_qb_names(all_games[is_ours & all_games["result"].notna()])
    games["kickoff_utc"] = match_videos.kickoff_times_utc(games)
    return games.sort_values("kickoff_utc").reset_index(drop=True)


def drama_table():
    seasons = []
    for season in paths.SEASONS:
        plays = pd.read_parquet(paths.NFLVERSE_DIR / f"play_by_play_{season}.parquet", columns=[
            "game_id", "season_type", "qtr", "game_seconds_remaining", "vegas_home_wp",
            "total_home_score", "total_away_score", "order_sequence"])
        seasons.append(drama.drama_for_season(plays))
    return pd.concat(seasons, ignore_index=True)


def build_games_table(all_games, team_views, markets, qb_views, leverage, streaming, highlight_views=None):
    games = load_completed_regular_season(all_games)

    rated_games, _ratings = elo.run_elo(all_games)
    games = games.merge(rated_games[["game_id", "home_elo_pre", "away_elo_pre"]], on="game_id", how="left")
    games = games.merge(records_going_in(games), on="game_id", how="left")

    population = markets.set_index("team")["metro_population_2024"]
    games["home_log_market"] = np.log(games["home_team"].map(population))
    games["away_log_market"] = np.log(games["away_team"].map(population))

    qb_lookup = qb_views.set_index(["qb_name", "season"])["qb_preseason_daily_views"]
    for side in ["home", "away"]:
        keys = list(zip(games[f"{side}_qb_name"], games["season"]))
        games[f"{side}_qb_preseason_views"] = [qb_lookup.get(key, np.nan) for key in keys]
        games[f"{side}_qb_log_views"] = np.log1p(games[f"{side}_qb_preseason_views"])

    games = games.merge(drama_table(), on="game_id", how="left")
    games = games.merge(leverage.drop(columns=["season", "week"]), on="game_id", how="left")
    for column in ["home_playoff_leverage", "away_playoff_leverage",
                   "home_division_leverage", "away_division_leverage"]:
        # NaN means one side of the game never happened in 20,000 runs: the
        # team's fate was already settled, so nothing was at stake.
        games[f"{column}_was_undefined"] = games[column].isna()
        games[column] = games[column].fillna(0.0)
    games["max_playoff_leverage"] = games[["home_playoff_leverage", "away_playoff_leverage"]].max(axis=1)
    games["total_playoff_leverage"] = games["home_playoff_leverage"] + games["away_playoff_leverage"]
    games["total_division_leverage"] = games["home_division_leverage"] + games["away_division_leverage"]

    games["slot"] = [time_slot(game_id, gameday, gametime, location) for game_id, gameday, gametime, location
                     in zip(games["game_id"], games["gameday"], games["gametime"], games["location"])]
    games["games_in_same_window"] = count_games_in_same_window(games)

    streaming_keys = set(zip(streaming["season"], streaming["week"], streaming["away_team"], streaming["home_team"]))
    games["streaming_exclusive"] = [key in streaming_keys for key in
                                    zip(games["season"], games["week"], games["away_team"], games["home_team"])]

    games = games.merge(wikipedia_features(games, team_views), on="game_id", how="left")

    if highlight_views is not None:
        games = games.merge(highlight_views, on="game_id", how="left")
        games["log_highlight_views"] = np.log(games["highlight_views"])
    else:
        games["highlight_views"] = np.nan
        games["log_highlight_views"] = np.nan

    games["season_week"] = games["season"].astype(str) + "_" + games["week"].astype(str).str.zfill(2)
    return games
