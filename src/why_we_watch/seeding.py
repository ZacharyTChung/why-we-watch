"""NFL playoff seeding with the official tiebreakers, through strength of schedule.

Same depth as nflseedR's tiebreaker_depth = 3: head-to-head, division record,
common games, conference record, strength of victory, strength of schedule,
then a coin flip. (The later steps, like points-based rankings, are skipped.)

Everything is computed from three 32 x 32 tables for a season:
    wins[i, j]  = games team i beat team j
    ties[i, j]  = games team i tied team j
    games[i, j] = games team i played team j
From these we can read any record we need: overall, head-to-head, division,
conference, against common opponents. The same code seeds the real 2021-2025
seasons (the M2 check) and every simulated season.

Win percentage counts a tie as half a win, and is always used instead of total
wins: teams can play different numbers of games (the canceled 2022 Bills vs
Bengals game left both with 16).
"""

from dataclasses import dataclass

import numpy as np

from why_we_watch import teams

TEAM_LIST = teams.ALL_TEAMS
TEAM_INDEX = {team_abbr: position for position, team_abbr in enumerate(TEAM_LIST)}
NUMBER_OF_TEAMS = len(TEAM_LIST)

DIVISION_OF = np.array([teams.division(team_abbr) for team_abbr in TEAM_LIST])
CONFERENCE_OF = np.array([teams.conference(team_abbr) for team_abbr in TEAM_LIST])

# Two percentages closer than this are treated as equal (they are ratios of
# small whole numbers, so real differences are far larger).
TIE_TOLERANCE = 1e-9

DIVISION_WINNERS_PER_CONFERENCE = 4
WILD_CARDS_PER_CONFERENCE = 3


@dataclass
class SeasonRecord:
    wins: np.ndarray
    ties: np.ndarray
    games: np.ndarray

    def __post_init__(self):
        # Computed once because every tiebreaker reads it many times.
        self._win_points = self.wins + 0.5 * self.ties
        self._overall_pct = self._win_points.sum(axis=1) / np.maximum(self.games.sum(axis=1), 1)

    def win_points(self):
        """Wins plus half a point per tie, for every pair of teams."""
        return self._win_points

    def win_pct(self, team, opponents=None):
        """Win percentage of team against a set of opponents (all teams if None)."""
        if opponents is None:
            return self._overall_pct[team]
        games_played = self.games[team, opponents].sum()
        if games_played == 0:
            return 0.0
        return self.win_points()[team, opponents].sum() / games_played


def record_from_games(home_teams, away_teams, home_results):
    """Build a SeasonRecord from lists of games.

    home_results: 1 for a home win, 0 for an away win, 0.5 for a tie.
    Canceled games are simply not in the lists.
    """
    wins = np.zeros((NUMBER_OF_TEAMS, NUMBER_OF_TEAMS))
    ties = np.zeros((NUMBER_OF_TEAMS, NUMBER_OF_TEAMS))
    games = np.zeros((NUMBER_OF_TEAMS, NUMBER_OF_TEAMS))
    for home_team, away_team, home_result in zip(home_teams, away_teams, home_results):
        home = TEAM_INDEX[home_team] if isinstance(home_team, str) else int(home_team)
        away = TEAM_INDEX[away_team] if isinstance(away_team, str) else int(away_team)
        games[home, away] += 1
        games[away, home] += 1
        if home_result == 1:
            wins[home, away] += 1
        elif home_result == 0:
            wins[away, home] += 1
        else:
            ties[home, away] += 1
            ties[away, home] += 1
    return SeasonRecord(wins, ties, games)


# ---------------------------------------------------------------------------
# The individual tiebreaker measures. Each returns one number per team in the
# group; a bigger number is better.
# ---------------------------------------------------------------------------

def head_to_head(record, group):
    """Win percentage in games among the tied teams only."""
    return [record.win_pct(team, group) for team in group]


def division_record(record, group):
    return [record.win_pct(team, np.where(DIVISION_OF == DIVISION_OF[team])[0]) for team in group]


def conference_record(record, group):
    return [record.win_pct(team, np.where(CONFERENCE_OF == CONFERENCE_OF[team])[0]) for team in group]


def common_opponents(record, group):
    """Teams that every team in the group played at least once."""
    played_by_all = np.ones(NUMBER_OF_TEAMS, dtype=bool)
    for team in group:
        played_by_all &= record.games[team] > 0
    return np.where(played_by_all)[0]


def common_games_record(record, group):
    opponents = common_opponents(record, group)
    return [record.win_pct(team, opponents) for team in group]


def has_enough_common_games(record, group, minimum_games=4):
    """Wild card ties only use common games when each team has at least four."""
    opponents = common_opponents(record, group)
    for team in group:
        if record.games[team, opponents].sum() < minimum_games:
            return False
    return True


def overall_pct_of_every_team(record):
    points = record.win_points().sum(axis=1)
    played = record.games.sum(axis=1)
    return points, played


def strength_of_victory(record, group):
    """Combined win percentage of the teams each team beat (counted once per win)."""
    points, played = overall_pct_of_every_team(record)
    values = []
    for team in group:
        beaten_times = record.wins[team]
        total_played = (beaten_times * played).sum()
        values.append((beaten_times * points).sum() / total_played if total_played > 0 else 0.0)
    return values


def strength_of_schedule(record, group):
    """Combined win percentage of every opponent (counted once per game)."""
    points, played = overall_pct_of_every_team(record)
    values = []
    for team in group:
        times_played = record.games[team]
        values.append((times_played * points).sum() / (times_played * played).sum())
    return values


def leaders(group, values):
    best_value = max(values)
    return [team for team, value in zip(group, values) if best_value - value < TIE_TOLERANCE]


def coin_flip(group, rng):
    return group[int(rng.integers(len(group)))]


# ---------------------------------------------------------------------------
# Division ties: who ranks highest among teams in the same division.
# ---------------------------------------------------------------------------

DIVISION_STEPS = [head_to_head, division_record, common_games_record, conference_record,
                  strength_of_victory, strength_of_schedule]


def best_in_division_tie(record, group, rng):
    """Return the team that wins a tie among teams from one division."""
    if len(group) == 1:
        return group[0]
    for step in DIVISION_STEPS:
        still_tied = leaders(group, step(record, group))
        if len(still_tied) == 1:
            return still_tied[0]
        if len(still_tied) < len(group):
            # Some teams dropped out: start over from step 1 with the teams left
            # (two teams then use the two-team rules, as the official procedure says).
            return best_in_division_tie(record, still_tied, rng)
    return coin_flip(group, rng)


# ---------------------------------------------------------------------------
# Ties between teams from different divisions (wild cards and seeding of
# division winners).
# ---------------------------------------------------------------------------

def head_to_head_sweep(record, group):
    """For three or more teams: a team that beat every other one wins; a team that
    lost to every other one drops out. Otherwise head-to-head does not apply."""
    for team in group:
        others = [other for other in group if other != team]
        beat_everyone = all(record.wins[team, other] == record.games[team, other] > 0 for other in others)
        if beat_everyone:
            return [team]
    survivors = []
    for team in group:
        others = [other for other in group if other != team]
        lost_to_everyone = all(record.wins[other, team] == record.games[team, other] > 0 for other in others)
        if not lost_to_everyone:
            survivors.append(team)
    return survivors if survivors else list(group)


def best_in_wild_card_tie(record, group, division_rank, rng):
    """Return the team that wins a tie among teams that may come from different divisions.

    division_rank[team] is the team's finishing place inside its own division,
    which is decided first: only the highest-placed tied team from each
    division can take part.
    """
    if len(group) == 1:
        return group[0]

    divisions_in_group = set(DIVISION_OF[team] for team in group)
    if len(divisions_in_group) == 1:
        return best_in_division_tie(record, group, rng)

    # Keep only the best-placed team from each division.
    reduced_group = []
    for division_name in divisions_in_group:
        same_division = [team for team in group if DIVISION_OF[team] == division_name]
        reduced_group.append(min(same_division, key=lambda team: division_rank[team]))
    reduced_group.sort()
    if len(reduced_group) < len(group):
        return best_in_wild_card_tie(record, reduced_group, division_rank, rng)

    if len(group) == 2:
        steps = []
        first_team, second_team = group
        if record.games[first_team, second_team] > 0:
            steps.append(head_to_head)
        steps += [conference_record]
        if has_enough_common_games(record, group):
            steps.append(common_games_record)
        steps += [strength_of_victory, strength_of_schedule]
        for step in steps:
            still_tied = leaders(group, step(record, group))
            if len(still_tied) == 1:
                return still_tied[0]
        return coin_flip(group, rng)

    # Three or more teams from different divisions.
    after_sweep = head_to_head_sweep(record, group)
    if len(after_sweep) == 1:
        return after_sweep[0]
    if len(after_sweep) < len(group):
        return best_in_wild_card_tie(record, after_sweep, division_rank, rng)

    steps = [conference_record]
    if has_enough_common_games(record, group):
        steps.append(common_games_record)
    steps += [strength_of_victory, strength_of_schedule]
    for step in steps:
        still_tied = leaders(group, step(record, group))
        if len(still_tied) == 1:
            return still_tied[0]
        if len(still_tied) < len(group):
            return best_in_wild_card_tie(record, still_tied, division_rank, rng)
    return coin_flip(group, rng)


# ---------------------------------------------------------------------------
# Putting it together
# ---------------------------------------------------------------------------

def order_teams(record, team_group, pick_best, how_many=None):
    """Order teams by win percentage. Within a group tied on win percentage,
    pick the best team, place it, then run the tiebreaker again on the rest
    (the official rules restart the procedure after each team is placed).

    how_many: stop once this many teams are placed (the simulator only needs
    to know who the top three wild cards are, not the order of the rest)."""
    remaining = sorted(team_group, key=lambda team: -record.win_pct(team))
    if how_many is None:
        how_many = len(team_group)
    ordered = []
    while remaining and len(ordered) < how_many:
        top_pct = record.win_pct(remaining[0])
        tied_at_top = [team for team in remaining if abs(record.win_pct(team) - top_pct) < TIE_TOLERANCE]
        best_team = pick_best(tied_at_top)
        ordered.append(best_team)
        remaining.remove(best_team)
    return ordered


CONFERENCE_TEAMS = {
    conference_name: [TEAM_INDEX[team] for team in teams.teams_in_conference(conference_name)]
    for conference_name in ["AFC", "NFC"]
}


def rank_divisions(record, conference_teams, rng):
    """Finishing place of every team inside its division, and the winners."""
    division_rank = {}
    division_winners = []
    for division_name in sorted(set(DIVISION_OF[conference_teams])):
        division_teams = [team for team in conference_teams if DIVISION_OF[team] == division_name]
        division_order = order_teams(record, division_teams,
                                     lambda group: best_in_division_tie(record, group, rng))
        for place, team in enumerate(division_order):
            division_rank[team] = place
        division_winners.append(division_order[0])
    return division_rank, division_winners


def seed_conference(record, conference_name, rng):
    """Return the 7 playoff teams of a conference in seed order, plus each
    division's winner."""
    conference_teams = CONFERENCE_TEAMS[conference_name]
    division_rank, division_winners = rank_divisions(record, conference_teams, rng)

    def pick_across_divisions(group):
        return best_in_wild_card_tie(record, group, division_rank, rng)

    seeded_winners = order_teams(record, division_winners, pick_across_divisions)

    other_teams = [team for team in conference_teams if team not in division_winners]
    wild_cards = order_teams(record, other_teams, pick_across_divisions, how_many=WILD_CARDS_PER_CONFERENCE)

    return seeded_winners + wild_cards, division_winners


def seed_league(record, rng=None):
    """Return {conference: [team abbreviations in seed order]} and the set of division winners."""
    if rng is None:
        rng = np.random.default_rng(0)
    seeds = {}
    all_division_winners = []
    for conference_name in ["AFC", "NFC"]:
        seeded, division_winners = seed_conference(record, conference_name, rng)
        seeds[conference_name] = [TEAM_LIST[team] for team in seeded]
        all_division_winners += [TEAM_LIST[team] for team in division_winners]
    return seeds, set(all_division_winners)


def playoff_teams_fast(record, rng):
    """Who makes the playoffs and who wins each division, without ordering the
    seeds. Same tiebreakers as seed_league, used inside the simulator."""
    playoff_teams = []
    division_winners_all = []
    for conference_name in ["AFC", "NFC"]:
        conference_teams = CONFERENCE_TEAMS[conference_name]
        division_rank, division_winners = rank_divisions(record, conference_teams, rng)
        other_teams = [team for team in conference_teams if team not in division_winners]
        wild_cards = order_teams(
            record, other_teams,
            lambda group: best_in_wild_card_tie(record, group, division_rank, rng),
            how_many=WILD_CARDS_PER_CONFERENCE,
        )
        playoff_teams += division_winners + wild_cards
        division_winners_all += division_winners
    return playoff_teams, division_winners_all
