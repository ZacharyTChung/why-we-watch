# Data dictionary: data/processed/games_table.parquet

One row per completed regular season game, 2021 through the data freeze (2026-11-30). Built by `scripts/m3_build_games_table.py` using `src/why_we_watch/features.py`.

**Timing** says when the value is known:
- **pre**: before kickoff, so it may be used to predict.
- **post**: only after the game. Never used as a predictor in M6.
- **id**: identifiers and labels.

## Identifiers and schedule (from nflverse games.csv)

| Column | Timing | Meaning |
|---|---|---|
| game_id | id | nflverse id, `season_week_AWAY_HOME` |
| season, week | id | NFL season (the 2026 season runs into Jan 2027) and regular season week |
| season_week | id | `2024_06` style key for the season-week fixed effects |
| gameday, weekday, gametime | pre | Kickoff date and time, **US Eastern** (checked: London games show 09:30) |
| kickoff_utc | pre | Kickoff converted to UTC |
| home_team, away_team | pre | nflverse abbreviations. At neutral sites "home" is only the designated team |
| home_score, away_score, result, total, overtime | post | Final score; result = home minus away |
| location | pre | Home or Neutral |
| div_game | pre | 1 if a division game |
| spread_line, home_moneyline, away_moneyline | pre | Closing betting lines; spread_line is positive when home is favored |
| home_qb_name, away_qb_name | pre | Starting quarterbacks (spot-checked against the play-by-play's main passer) |
| (the other nflverse columns) | mixed | Carried through unchanged from games.csv |

## Who played

| Column | Timing | Meaning |
|---|---|---|
| home_elo_pre, away_elo_pre | pre | Elo rating before the game (src/why_we_watch/elo.py) |
| home_wins_before, home_losses_before, home_ties_before (and away_) | pre | Season record going into the game |
| home_win_pct_before, away_win_pct_before | pre | Win percentage with ties as half a win; 0.5 before a team's first game |
| home_log_market, away_log_market | pre | Natural log of the home metro population (data/reference/team_markets.csv, Census 2024 estimates). Constant within a team |
| home_qb_preseason_views, away_qb_preseason_views | pre | Starting QB's median daily Wikipedia views over the 60 days before that season's first game (star power) |
| home_qb_log_views, away_qb_log_views | pre | log(1 + the above) |

## Game quality (drama). All post.

| Column | Meaning |
|---|---|
| late_swing | Sum of absolute play-to-play changes in the home win chance during the last 5:00 of the 4th quarter plus overtime (CLAUDE.md section 9) |
| total_swing | The same over the whole game |
| late_favorite_flips | Times the favored side changed during the finish |
| went_to_overtime | True if any overtime play |
| final_margin | Absolute final point margin |
| lead_changes | Times the scoreboard leader changed (tied scores are not a lead) |

## Stakes (from the M2 simulator). All pre.

| Column | Meaning |
|---|---|
| sim_home_win_chance | Home win chance used for this game in the simulation: moneyline with the margin removed, else spread with a normal model |
| home_playoff_odds, away_playoff_odds | P(make playoffs) before the week |
| home_playoff_leverage, away_playoff_leverage | P(playoffs given a win) minus P(playoffs given a loss), 20,000 simulations |
| home_division_leverage, away_division_leverage | The same for winning the division |
| *_was_undefined | True when one outcome never happened in 20,000 runs (fate already settled); the leverage is then set to 0 |
| max_playoff_leverage, total_playoff_leverage, total_division_leverage | Game-level summaries |

## When it aired. All pre.

| Column | Meaning |
|---|---|
| slot | thursday_night, sunday_early, sunday_late, sunday_night, monday_night, international, holiday, saturday, other. International and holiday are checked first; holidays are Thanksgiving, the day after, and Christmas Day |
| games_in_same_window | Games (including this one) kicking off within 60 minutes of it on the same day |
| streaming_exclusive | Nationally streamed only on YouTube, Netflix, Peacock, ESPN+ or a non-Thursday Prime Video game (data/reference/streaming_exclusives.csv, sourced) |

## Wikipedia features

Wikipedia days are UTC days. A team's "game days" are its game date and the day after, because night games end after midnight UTC and the post-game spike lands on the next UTC day.

| Column | Timing | Meaning |
|---|---|---|
| home_wiki_baseline, away_wiki_baseline | pre | Median daily views over the 28 days before game day, skipping the team's game days |
| home_buzz, away_buzz | pre | log(mean views over the 3 days before game day + 1) minus log(baseline + 1). The last day used ends at 00:00 UTC on game day, before any kickoff (tested) |
| home_wiki_views_game_day, away_wiki_views_game_day | post | Views on the UTC game day (it contains the game for afternoon kickoffs) |
| home_wiki_views_day_after, away_wiki_views_day_after | post | Views on the UTC day after game day |
| home_wiki_lift, away_wiki_lift | post | log(average of game-day and day-after views + 1) minus log(baseline + 1) |
| wiki_lift | post | **"Surge" outcome** for drama and stakes: average of the two teams' two-day lifts (surge compared with each team's own normal; most brand signal is divided out). Two days because Wikipedia days are UTC: a night game's live finish lands on the next UTC day while an afternoon game's lands on game day, so a one-day window would count the finish for night games only and bias the drama and slot effects |
| home_wiki_lift_one_day, away_wiki_lift_one_day, wiki_lift_one_day | post | Robustness check: the same lift using the day after only |
| home_wiki_two_day_views, away_wiki_two_day_views | post | Each team's average daily views over game day and the day after |
| wiki_views_total | post | Raw views: the two teams' two-day views added together (brand included) |
| wiki_log_views | post | log(wiki_views_total + 1) |
| home_wiki_excess_views, away_wiki_excess_views | post | Two-day views minus the team's baseline, in raw counts (extra readers per day) |
| wiki_excess_views | post | Both teams' excess views added together |
| wiki_excess | post | **Main Wikipedia outcome** (decided 2026-11-30, see PROGRESS.md): asinh(wiki_excess_views / 2,100). The scale is about the median team baseline; see docs/explained.md for the transform |

## YouTube outcome

| Column | Timing | Meaning |
|---|---|---|
| highlight_views | post | View count of the matched official highlight video at the snapshot time. **Empty until a YouTube API key is added** |
| log_highlight_views | post | **Outcome.** log of the above; only compared within a season-week |
