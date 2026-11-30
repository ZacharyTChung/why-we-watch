"""Match official NFL YouTube highlight videos to nflverse game_ids.

Real title seen on the channel (fetched from its public feed on 2026-11-30):
    "Las Vegas Raiders vs Cleveland Browns Game Highlights | 2026 NFL Season Week 12"
Older seasons used other wordings ("vs." with a period, "| 2022 Week 1 Game
Highlights"), so the matcher does not rely on word order. It finds the two team
names anywhere in the title, reads the season and week if present, and then
looks for the game between those two teams that kicked off shortly before the
upload.
"""

import re

import pandas as pd

from why_we_watch import teams

# Titles containing any of these are not the standard full-game highlight video.
NOT_FULL_GAME_WORDS = [
    "condensed",
    "extended",
    "every throw",
    "every catch",
    "every play",
    "best plays",
    "top plays",
    "mic'd up",
    "micd up",
    "film",
    "all-22",
    "inside the",
    "postgame",
    "press conference",
    "reaction",
    "#shorts",
]

# YouTube Shorts are at most three minutes long; real full-game highlight
# videos run well over ten minutes.
SHORTEST_FULL_HIGHLIGHT_SECONDS = 4 * 60

# A highlight video goes up within hours of the final whistle. Anything posted
# more than this long after kickoff is a recap or a rewatch, not the main video.
LONGEST_UPLOAD_DELAY_DAYS = 6


def is_full_game_highlight(title, duration_seconds=None):
    """True for the one standard highlight video per game; False for clips and variants."""
    lowered_title = title.lower()
    if "highlights" not in lowered_title:
        return False
    for word in NOT_FULL_GAME_WORDS:
        if word in lowered_title:
            return False
    if duration_seconds is not None and duration_seconds < SHORTEST_FULL_HIGHLIGHT_SECONDS:
        return False
    return True


def find_teams_in_title(title):
    """Return the team abbreviations named in a title, in the order they appear.

    Each piece of text can only be used once, so "New York Giants" counts as the
    Giants and its "Giants" is not counted again.
    """
    remaining_title = title
    found = []  # list of (position in title, team)

    # Try every name of every team, longest names first across all teams.
    all_names = []
    for team_abbr in teams.ALL_TEAMS:
        for name in teams.all_names_for_team(team_abbr):
            all_names.append((name, team_abbr))
    all_names.sort(key=lambda pair: len(pair[0]), reverse=True)

    for name, team_abbr in all_names:
        pattern = r"\b" + re.escape(name) + r"\b"
        for match in re.finditer(pattern, remaining_title, flags=re.IGNORECASE):
            found.append((match.start(), team_abbr))
            # Blank out the matched text with spaces so positions stay the same.
            blank = " " * (match.end() - match.start())
            remaining_title = remaining_title[: match.start()] + blank + remaining_title[match.end():]

    found.sort()
    teams_in_order = []
    for _position, team_abbr in found:
        if team_abbr not in teams_in_order:
            teams_in_order.append(team_abbr)
    return teams_in_order


def parse_season_and_week(title):
    """Read 'NFL 2023 Season Week 10' style text. Returns (season or None, week or None)."""
    season = None
    week = None
    season_match = re.search(r"\b(20[12]\d)\b", title)
    if season_match:
        season = int(season_match.group(1))
    week_match = re.search(r"\bWeek\s+(\d{1,2})\b", title, flags=re.IGNORECASE)
    if week_match:
        week = int(week_match.group(1))
    return season, week


def kickoff_times_utc(games):
    """nflverse gametime is US Eastern local time; convert kickoff to UTC."""
    local_kickoff = pd.to_datetime(games["gameday"] + " " + games["gametime"].fillna("13:00"))
    eastern_kickoff = local_kickoff.dt.tz_localize("America/New_York")
    return eastern_kickoff.dt.tz_convert("UTC")


def match_video_to_game(title, published_at_utc, games):
    """Find the game_id a highlight video belongs to.

    games must have columns game_id, season, week, home_team, away_team and
    kickoff_utc. Returns (game_id or None, reason text).
    """
    title_teams = find_teams_in_title(title)
    if len(title_teams) != 2:
        return None, f"found {len(title_teams)} teams in title"

    season, week = parse_season_and_week(title)
    published_at = pd.Timestamp(published_at_utc)

    first_team, second_team = title_teams
    is_this_pair = (
        ((games["home_team"] == first_team) & (games["away_team"] == second_team))
        | ((games["home_team"] == second_team) & (games["away_team"] == first_team))
    )
    candidates = games[is_this_pair]
    if season is not None:
        candidates = candidates[candidates["season"] == season]
    if week is not None:
        candidates = candidates[candidates["week"] == week]

    # The video must come out after kickoff and within a few days of it.
    upload_delay = published_at - candidates["kickoff_utc"]
    in_window = (upload_delay > pd.Timedelta(0)) & (upload_delay <= pd.Timedelta(days=LONGEST_UPLOAD_DELAY_DAYS))
    candidates = candidates[in_window]

    if len(candidates) == 0:
        return None, "no game between these teams kicked off in the days before upload"
    if len(candidates) > 1:
        return None, "more than one game fits"
    return candidates["game_id"].iloc[0], "matched"


def match_all_videos(videos, games):
    """videos: columns video_id, title, published_at, duration_seconds, found_by.

    Returns (matched, unmatched). matched has one row per game_id: when a game
    has several candidate videos, the earliest upload is kept, because that is
    the channel's main highlight post and later ones are re-uploads.
    """
    games = games.copy()
    if "kickoff_utc" not in games.columns:
        games["kickoff_utc"] = kickoff_times_utc(games)

    matched_rows = []
    unmatched_rows = []
    for video in videos.itertuples():
        if not is_full_game_highlight(video.title, video.duration_seconds):
            continue
        game_id, reason = match_video_to_game(video.title, video.published_at, games)
        if game_id is None:
            unmatched_rows.append({"video_id": video.video_id, "title": video.title,
                                   "published_at": video.published_at, "reason": reason})
        else:
            matched_rows.append({"video_id": video.video_id, "title": video.title,
                                 "published_at": video.published_at, "game_id": game_id,
                                 "found_by": video.found_by})

    matched = pd.DataFrame(matched_rows, columns=["video_id", "title", "published_at", "game_id", "found_by"])
    matched = matched.drop_duplicates(subset="video_id")
    matched["videos_for_this_game"] = matched.groupby("game_id")["video_id"].transform("count")
    matched = matched.sort_values("published_at").drop_duplicates(subset="game_id", keep="first")
    unmatched = pd.DataFrame(unmatched_rows, columns=["video_id", "title", "published_at", "reason"])
    return matched.reset_index(drop=True), unmatched
