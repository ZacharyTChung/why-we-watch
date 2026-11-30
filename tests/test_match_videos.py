"""Title matching. The first title is a real one from the NFL channel's public
feed (2026-11-30); the others are the older wordings the channel has used, with
real games so the expected game_id is known."""

import pandas as pd
import pytest

from why_we_watch import match_videos, paths


@pytest.fixture(scope="module")
def regular_season_games():
    games = pd.read_csv(paths.NFLVERSE_DIR / "games.csv")
    games = games[(games["season"] >= 2021) & (games["game_type"] == "REG")].copy()
    games["kickoff_utc"] = match_videos.kickoff_times_utc(games)
    return games


@pytest.mark.parametrize("title, published_at, expected_game_id", [
    # Real title from the channel feed.
    ("Las Vegas Raiders vs Cleveland Browns Game Highlights | 2026 NFL Season Week 12",
     "2026-11-30T05:30:50Z", "2026_12_LV_CLE"),
    # Older style with a period after "vs".
    ("Buffalo Bills vs. Los Angeles Rams | 2022 Week 1 Game Highlights",
     "2022-09-09T03:30:00Z", "2022_01_BUF_LA"),
    # Renamed team: Washington was the "Football Team" in 2021.
    ("Washington Football Team vs. Philadelphia Eagles | 2021 Week 15 Game Highlights",
     "2021-12-22T03:00:00Z", "2021_15_WAS_PHI"),
    # Neutral site in Brazil: Philadelphia is the designated home team, but the
    # title order should not matter.
    ("Green Bay Packers vs. Philadelphia Eagles Game Highlights | NFL 2024 Season Week 1",
     "2024-09-07T04:00:00Z", "2024_01_GB_PHI"),
    # Neutral site in London with the home team named first.
    ("Jacksonville Jaguars vs. Atlanta Falcons Game Highlights | NFL 2023 Season Week 4",
     "2023-10-01T17:00:00Z", "2023_04_ATL_JAX"),
    # Two New York teams in one title must not be confused.
    ("New York Giants vs. New York Jets Game Highlights | NFL 2023 Season Week 8",
     "2023-10-29T21:00:00Z", "2023_08_NYJ_NYG"),
    # Two Los Angeles teams.
    ("Los Angeles Rams vs. Los Angeles Chargers | 2022 Week 17 Game Highlights",
     "2023-01-02T00:30:00Z", "2022_17_LA_LAC"),
])
def test_real_style_titles_match(regular_season_games, title, published_at, expected_game_id):
    game_id, reason = match_videos.match_video_to_game(title, published_at, regular_season_games)
    assert game_id == expected_game_id, reason


def test_division_rematch_uses_week_and_upload_date(regular_season_games):
    # Bills and Dolphins play twice a season; the week number picks the right one.
    week_2 = "Buffalo Bills vs. Miami Dolphins Game Highlights | NFL 2024 Season Week 2"
    game_id, _ = match_videos.match_video_to_game(week_2, "2024-09-13T04:00:00Z", regular_season_games)
    assert game_id == "2024_02_BUF_MIA"
    # With no season or week in the title, the upload date decides.
    no_week = "Dolphins vs. Bills Game Highlights"
    game_id, _ = match_videos.match_video_to_game(no_week, "2024-11-04T00:00:00Z", regular_season_games)
    assert game_id == "2024_09_MIA_BUF"


def test_upload_before_kickoff_does_not_match(regular_season_games):
    title = "Las Vegas Raiders vs Cleveland Browns Game Highlights | 2026 NFL Season Week 12"
    game_id, _ = match_videos.match_video_to_game(title, "2026-11-29T12:00:00Z", regular_season_games)
    assert game_id is None


def test_nickname_not_double_counted():
    assert match_videos.find_teams_in_title("New York Giants vs. Washington Commanders") == ["NYG", "WAS"]
    assert match_videos.find_teams_in_title("Giants vs. Commanders Highlights") == ["NYG", "WAS"]
    assert match_videos.find_teams_in_title("49ers vs Rams Game Highlights") == ["SF", "LA"]


@pytest.mark.parametrize("title, duration, expected", [
    ("Las Vegas Raiders vs Cleveland Browns Game Highlights | 2026 NFL Season Week 12", 900, True),
    ("Chiefs vs. Bills Condensed Game | 2024 Week 11", 2400, False),
    ("Chiefs vs. Bills Extended Highlights | 2024 Week 11", 1500, False),
    ("Best Plays From Sunday! | 2026 NFL Season Week 12", 600, False),
    ("Fernando Mendoza Every Throw & Run in First Career Win | Week 12", 400, False),
    ("Chiefs vs. Bills Game Highlights #shorts", 50, False),
    ("Chiefs vs. Bills Game Highlights", 58, False),  # a Short without the hashtag
])
def test_only_full_game_highlights_kept(title, duration, expected):
    assert match_videos.is_full_game_highlight(title, duration) == expected


def test_duplicate_uploads_keep_earliest(regular_season_games):
    videos = pd.DataFrame([
        {"video_id": "b", "title": "Raiders vs Browns Game Highlights | 2026 NFL Season Week 12",
         "published_at": "2026-11-30T09:00:00Z", "duration_seconds": 800, "found_by": "uploads_playlist"},
        {"video_id": "a", "title": "Las Vegas Raiders vs Cleveland Browns Game Highlights | 2026 NFL Season Week 12",
         "published_at": "2026-11-30T05:30:50Z", "duration_seconds": 800, "found_by": "uploads_playlist"},
    ])
    matched, unmatched = match_videos.match_all_videos(videos, regular_season_games)
    assert list(matched["video_id"]) == ["a"]
    assert matched["videos_for_this_game"].iloc[0] == 2
    assert len(unmatched) == 0
