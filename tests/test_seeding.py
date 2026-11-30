import numpy as np
import pandas as pd
import pytest

from why_we_watch import paths, seeding

T = seeding.TEAM_INDEX


@pytest.fixture(scope="module")
def all_games():
    return pd.read_csv(paths.NFLVERSE_DIR / "games.csv")


@pytest.fixture(scope="module")
def real_seeds():
    return pd.read_csv(paths.REFERENCE_DIR / "playoff_seeds.csv", comment="#")


def season_record(all_games, season):
    regular_season = all_games[(all_games["season"] == season) & (all_games["game_type"] == "REG")]
    home_results = []
    for margin in regular_season["result"]:
        home_results.append(1.0 if margin > 0 else 0.0 if margin < 0 else 0.5)
    return seeding.record_from_games(regular_season["home_team"], regular_season["away_team"], home_results)


@pytest.mark.parametrize("season", [2021, 2022, 2023, 2024, 2025])
def test_reproduces_real_playoff_seeds(all_games, real_seeds, season):
    seeds, _winners = seeding.seed_league(season_record(all_games, season))
    for conference_name in ["AFC", "NFC"]:
        real = real_seeds[(real_seeds["season"] == season) & (real_seeds["conference"] == conference_name)]
        assert seeds[conference_name] == list(real.sort_values("seed")["team"])


@pytest.mark.parametrize("season", [2021, 2022, 2023, 2024, 2025])
def test_seed_file_agrees_with_wild_card_pairings(all_games, real_seeds, season):
    """The hand-entered seeds must match who actually hosted whom: 2 v 7, 3 v 6, 4 v 5."""
    wild_card_games = all_games[(all_games["season"] == season) & (all_games["game_type"] == "WC")]
    seed_of = {row.team: row.seed for row in real_seeds[real_seeds["season"] == season].itertuples()}
    for game in wild_card_games.itertuples():
        assert seed_of[game.home_team] + seed_of[game.away_team] == 9
        assert seed_of[game.home_team] < seed_of[game.away_team]


def test_canceled_2022_bills_bengals_game_is_not_played(all_games):
    record = season_record(all_games, 2022)
    assert record.games[T["BUF"]].sum() == 16
    assert record.games[T["CIN"]].sum() == 16
    assert record.games[T["KC"]].sum() == 17
    # Kansas City 14-3 (.824) ranks above Buffalo 13-3 (.8125) on win percentage.
    assert record.win_pct(T["KC"]) > record.win_pct(T["BUF"])


def test_2021_tie_counts_as_half_a_win(all_games):
    """Pittsburgh went 9-7-1 and Indianapolis 9-8. Same number of wins, but the
    tie puts Pittsburgh ahead, which is how they got the 7 seed."""
    record = season_record(all_games, 2021)
    assert record.win_pct(T["PIT"]) == pytest.approx(9.5 / 17)
    assert record.win_pct(T["IND"]) == pytest.approx(9 / 17)
    seeds, _winners = seeding.seed_league(record)
    assert "PIT" in seeds["AFC"] and "IND" not in seeds["AFC"]


def test_2022_ties_recorded_for_both_teams(all_games):
    record = season_record(all_games, 2022)
    assert record.ties[T["IND"], T["HOU"]] == 1
    assert record.ties[T["NYG"], T["WAS"]] == 1
    assert record.win_pct(T["NYG"]) == pytest.approx(9.5 / 17)


def make_record(game_list):
    """game_list: (winner, loser, times) tuples."""
    home_teams, away_teams, results = [], [], []
    for winner, loser, times in game_list:
        for _ in range(times):
            home_teams.append(winner)
            away_teams.append(loser)
            results.append(1.0)
    return seeding.record_from_games(home_teams, away_teams, results)


def test_three_team_division_tie_restarts_with_two_teams():
    """BUF, MIA and NE all 4-4. Head-to-head among the three is even, NE drops out
    on division record, and then the two-team rules restart at head-to-head,
    where BUF swept MIA. Without the restart, common games would pick MIA."""
    record = make_record([
        ("BUF", "MIA", 2), ("MIA", "NE", 2), ("NE", "BUF", 2),
        ("BUF", "NYJ", 2), ("MIA", "NYJ", 2), ("NYJ", "NE", 2),
        ("KC", "BUF", 2), ("KC", "MIA", 2), ("NE", "KC", 2),
    ])
    group = [T["BUF"], T["MIA"], T["NE"]]
    assert seeding.best_in_division_tie(record, group, np.random.default_rng(0)) == T["BUF"]


def test_two_team_wild_card_tie_uses_head_to_head():
    record = make_record([("PIT", "LAC", 1), ("LAC", "NYJ", 1), ("NYJ", "PIT", 1)])
    division_rank = {T["PIT"]: 1, T["LAC"]: 1}
    winner = seeding.best_in_wild_card_tie(record, [T["PIT"], T["LAC"]], division_rank, np.random.default_rng(0))
    assert winner == T["PIT"]


def test_three_team_wild_card_sweep():
    """MIA beat both other tied teams, so it wins even with a worse conference record."""
    record = make_record([
        ("MIA", "CLE", 1), ("MIA", "DEN", 1), ("CLE", "DEN", 1),
        ("CLE", "HOU", 3), ("DEN", "HOU", 3), ("MIA", "HOU", 1), ("DAL", "MIA", 2),
    ])
    division_rank = {T["MIA"]: 1, T["CLE"]: 1, T["DEN"]: 1}
    winner = seeding.best_in_wild_card_tie(
        record, [T["MIA"], T["CLE"], T["DEN"]], division_rank, np.random.default_rng(0))
    assert winner == T["MIA"]


def test_wild_card_tie_keeps_only_best_team_per_division():
    """Two Steelers-division teams tied with a Chargers team: the lower-placed
    division team cannot win the spot even if it beat the Chargers."""
    record = make_record([("CLE", "LAC", 1), ("LAC", "PIT", 1)])
    division_rank = {T["PIT"]: 1, T["CLE"]: 2, T["LAC"]: 1}
    winner = seeding.best_in_wild_card_tie(
        record, [T["PIT"], T["CLE"], T["LAC"]], division_rank, np.random.default_rng(0))
    assert winner == T["LAC"]


def test_fast_membership_matches_full_seeding(all_games):
    for season in [2021, 2022, 2023, 2024, 2025]:
        record = season_record(all_games, season)
        seeds, winners = seeding.seed_league(record)
        playoff_teams, division_winners = seeding.playoff_teams_fast(record, np.random.default_rng(0))
        assert set(seeding.TEAM_LIST[team] for team in playoff_teams) == set(seeds["AFC"] + seeds["NFC"])
        assert set(seeding.TEAM_LIST[team] for team in division_winners) == winners
