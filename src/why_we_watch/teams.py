"""The 32 teams: names, divisions and Wikipedia article titles.

nflverse uses one abbreviation per franchise for every season (WAS, LV, LA, LAC),
so renames only matter when we read text written by people: video titles and
Wikipedia article titles.
"""

# abbreviation: (full name, conference, division)
TEAM_INFO = {
    "BUF": ("Buffalo Bills", "AFC", "AFC East"),
    "MIA": ("Miami Dolphins", "AFC", "AFC East"),
    "NE": ("New England Patriots", "AFC", "AFC East"),
    "NYJ": ("New York Jets", "AFC", "AFC East"),
    "BAL": ("Baltimore Ravens", "AFC", "AFC North"),
    "CIN": ("Cincinnati Bengals", "AFC", "AFC North"),
    "CLE": ("Cleveland Browns", "AFC", "AFC North"),
    "PIT": ("Pittsburgh Steelers", "AFC", "AFC North"),
    "HOU": ("Houston Texans", "AFC", "AFC South"),
    "IND": ("Indianapolis Colts", "AFC", "AFC South"),
    "JAX": ("Jacksonville Jaguars", "AFC", "AFC South"),
    "TEN": ("Tennessee Titans", "AFC", "AFC South"),
    "DEN": ("Denver Broncos", "AFC", "AFC West"),
    "KC": ("Kansas City Chiefs", "AFC", "AFC West"),
    "LAC": ("Los Angeles Chargers", "AFC", "AFC West"),
    "LV": ("Las Vegas Raiders", "AFC", "AFC West"),
    "DAL": ("Dallas Cowboys", "NFC", "NFC East"),
    "NYG": ("New York Giants", "NFC", "NFC East"),
    "PHI": ("Philadelphia Eagles", "NFC", "NFC East"),
    "WAS": ("Washington Commanders", "NFC", "NFC East"),
    "CHI": ("Chicago Bears", "NFC", "NFC North"),
    "DET": ("Detroit Lions", "NFC", "NFC North"),
    "GB": ("Green Bay Packers", "NFC", "NFC North"),
    "MIN": ("Minnesota Vikings", "NFC", "NFC North"),
    "ATL": ("Atlanta Falcons", "NFC", "NFC South"),
    "CAR": ("Carolina Panthers", "NFC", "NFC South"),
    "NO": ("New Orleans Saints", "NFC", "NFC South"),
    "TB": ("Tampa Bay Buccaneers", "NFC", "NFC South"),
    "ARI": ("Arizona Cardinals", "NFC", "NFC West"),
    "LA": ("Los Angeles Rams", "NFC", "NFC West"),
    "SEA": ("Seattle Seahawks", "NFC", "NFC West"),
    "SF": ("San Francisco 49ers", "NFC", "NFC West"),
}

ALL_TEAMS = sorted(TEAM_INFO)

# Names a team has gone by in text during 2021-2026, besides its current full name.
# Washington played 2020-2021 as the "Washington Football Team" and became the
# Commanders in February 2022.
FORMER_FULL_NAMES = {
    "WAS": ["Washington Football Team"],
}

# Wikipedia article titles to add together for each team's daily pageviews.
# When an article is renamed, views before the move were logged under the old
# title, and views through the old title afterwards are still logged there, so
# summing every title the article has had captures all of its traffic.
WIKIPEDIA_TITLES = {}
for team_abbr, (full_name, _conference, _division) in TEAM_INFO.items():
    WIKIPEDIA_TITLES[team_abbr] = [full_name] + FORMER_FULL_NAMES.get(team_abbr, [])


def full_name(team_abbr):
    return TEAM_INFO[team_abbr][0]


def nickname(team_abbr):
    """The last word of the full name: 'Bills', '49ers', 'Commanders'."""
    return full_name(team_abbr).split(" ")[-1]


def conference(team_abbr):
    return TEAM_INFO[team_abbr][1]


def division(team_abbr):
    return TEAM_INFO[team_abbr][2]


def teams_in_conference(conference_name):
    return [team for team in ALL_TEAMS if conference(team) == conference_name]


def teams_in_division(division_name):
    return [team for team in ALL_TEAMS if division(team) == division_name]


def all_names_for_team(team_abbr):
    """Every way a video title might name this team, longest first.

    Longest first matters: "New York Giants" must be tried before "Giants" so
    that a title is not read as naming the same team twice.
    """
    names = [full_name(team_abbr), nickname(team_abbr)]
    for old_name in FORMER_FULL_NAMES.get(team_abbr, []):
        names.append(old_name)
        names.append(old_name.replace("Washington ", ""))  # "Football Team"
    return sorted(set(names), key=len, reverse=True)
