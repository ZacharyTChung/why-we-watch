import numpy as np
import pandas as pd
import pytest

from why_we_watch import features, match_videos


def small_schedule():
    games = pd.DataFrame([
        {"game_id": "2024_05_DAL_PIT", "season": 2024, "week": 5, "gameday": "2024-10-06",
         "gametime": "20:20", "home_team": "PIT", "away_team": "DAL", "result": -3, "location": "Home"},
        {"game_id": "2024_06_PIT_LV", "season": 2024, "week": 6, "gameday": "2024-10-13",
         "gametime": "16:05", "home_team": "LV", "away_team": "PIT", "result": -19, "location": "Home"},
        {"game_id": "2024_06_DET_DAL", "season": 2024, "week": 6, "gameday": "2024-10-13",
         "gametime": "16:25", "home_team": "DAL", "away_team": "DET", "result": -38, "location": "Home"},
    ])
    games["kickoff_utc"] = match_videos.kickoff_times_utc(games)
    return games


def fake_views(seed=0):
    days = pd.date_range("2024-08-01", "2024-11-30")
    rng = np.random.default_rng(seed)
    return pd.DataFrame({team: rng.integers(1000, 3000, len(days)).astype(float)
                         for team in ["DAL", "PIT", "LV", "DET"]}, index=days)


def test_pre_kickoff_features_ignore_anything_from_kickoff_on():
    """For each game, blow up every pageview from its game day onward: that
    game's pre-kickoff features must not change at all, while its after-game
    outcome must."""
    games = small_schedule()
    views = fake_views()
    before = features.wikipedia_features(games, views).set_index("game_id")

    for game in games.itertuples():
        corrupted = views.copy()
        corrupted.loc[corrupted.index >= pd.Timestamp(game.gameday)] *= 1000
        after = features.wikipedia_features(games, corrupted).set_index("game_id")
        for column in ["home_buzz", "away_buzz", "home_wiki_baseline", "away_wiki_baseline"]:
            assert after.loc[game.game_id, column] == before.loc[game.game_id, column]
        assert after.loc[game.game_id, "wiki_lift"] != pytest.approx(before.loc[game.game_id, "wiki_lift"])


def test_pre_kickoff_windows_end_before_every_kickoff():
    games = small_schedule()
    for game in games.itertuples():
        baseline_days, buzz_days = features.pre_kickoff_windows(game.gameday)
        last_day_end_utc = (buzz_days.max() + pd.Timedelta(days=1)).tz_localize("UTC")
        assert last_day_end_utc <= game.kickoff_utc
        assert baseline_days.max() == buzz_days.max()


def test_baseline_skips_game_days():
    games = small_schedule()
    views = fake_views()
    # Make Dallas's previous game day and the day after it enormous: the
    # baseline (a median of quiet days) must not move.
    spiky = views.copy()
    spiky.loc[pd.Timestamp("2024-10-06"), "DAL"] = 1e9
    spiky.loc[pd.Timestamp("2024-10-07"), "DAL"] = 1e9
    games_both = features.wikipedia_features(games, spiky)
    plain_both = features.wikipedia_features(games, views)
    dallas_home = games_both[games_both["game_id"] == "2024_06_DET_DAL"]
    assert dallas_home["home_wiki_baseline"].iloc[0] == plain_both[
        plain_both["game_id"] == "2024_06_DET_DAL"]["home_wiki_baseline"].iloc[0]


@pytest.mark.parametrize("game_id, gameday, gametime, location, expected", [
    ("2024_06_DET_DAL", "2024-10-13", "16:25", "Home", "sunday_late"),
    ("2024_06_X_Y", "2024-10-13", "13:00", "Home", "sunday_early"),
    ("2024_05_DAL_PIT", "2024-10-06", "20:20", "Home", "sunday_night"),
    ("2024_07_NE_JAX", "2024-10-20", "09:30", "Neutral", "international"),
    ("2024_01_GB_PHI", "2024-09-06", "20:15", "Neutral", "international"),  # Brazil, Friday night
    ("2021_01_GB_NO", "2021-09-12", "16:25", "Neutral", "sunday_late"),  # hurricane move, not abroad
    ("2024_12_NYG_DAL", "2024-11-28", "16:30", "Home", "holiday"),  # Thanksgiving
    ("2024_13_LV_KC", "2024-11-29", "15:00", "Home", "holiday"),  # Black Friday
    ("2024_17_KC_PIT", "2024-12-25", "13:00", "Home", "holiday"),  # Christmas on a Wednesday
    ("2024_02_BUF_MIA", "2024-09-12", "20:15", "Home", "thursday_night"),
    ("2024_01_NYJ_SF", "2024-09-09", "20:15", "Home", "monday_night"),
    ("2024_16_DEN_LAC", "2024-12-21", "16:30", "Home", "saturday"),
    ("2026_12_GB_LA", "2026-11-25", "20:00", "Home", "other"),  # Wednesday night
])
def test_time_slots(game_id, gameday, gametime, location, expected):
    assert features.time_slot(game_id, gameday, gametime, location) == expected


def test_thanksgiving_dates():
    assert features.thanksgiving(2024) == pd.Timestamp("2024-11-28")
    assert features.thanksgiving(2026) == pd.Timestamp("2026-11-26")


def test_records_going_in_count_ties_as_half():
    games = pd.DataFrame([
        {"game_id": "a", "season": 2022, "kickoff_utc": pd.Timestamp("2022-09-11", tz="UTC"),
         "home_team": "HOU", "away_team": "IND", "result": 0},
        {"game_id": "b", "season": 2022, "kickoff_utc": pd.Timestamp("2022-09-18", tz="UTC"),
         "home_team": "IND", "away_team": "JAX", "result": 3},
        {"game_id": "c", "season": 2022, "kickoff_utc": pd.Timestamp("2022-09-25", tz="UTC"),
         "home_team": "IND", "away_team": "KC", "result": 3},
    ])
    records = features.records_going_in(games).set_index("game_id")
    assert records.loc["a", "home_win_pct_before"] == 0.5  # no games yet
    assert records.loc["b", "home_ties_before"] == 1
    assert records.loc["c", "home_win_pct_before"] == pytest.approx(1.5 / 2)


def test_excess_transform_handles_negatives_and_is_symmetric():
    values = features.excess_transform([-4200.0, 0.0, 4200.0])
    assert values[1] == 0.0
    assert values[0] == pytest.approx(-values[2])
    # Near zero it is almost a straight line: half the scale gives about 0.48.
    assert features.excess_transform([features.EXCESS_SCALE_VIEWS / 2])[0] == pytest.approx(0.481, abs=0.01)


def test_excess_scale_matches_typical_baseline():
    """The fixed scale should stay close to the median team baseline in the data."""
    from why_we_watch import paths
    table_path = paths.PROCESSED_DIR / "games_table.parquet"
    if not table_path.exists():
        pytest.skip("games table not built yet")
    games = pd.read_parquet(table_path)
    baselines = pd.concat([games["home_wiki_baseline"], games["away_wiki_baseline"]])
    assert abs(baselines.median() / features.EXCESS_SCALE_VIEWS - 1) < 0.1
