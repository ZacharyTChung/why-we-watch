# Why We Watch: what drives NFL fan attention

This file is the complete spec for this project. It is written for a Claude Code session with no other context. Read all of it before writing code.

## 1. Context

I'm Zach, a USC Computer Science and Business student. This is a portfolio research project for sports media analytics and product roles. My earlier projects were Alpha Edge (a betting signal model that blends market prices with fan sentiment) and a paper that clusters Premier League players from their season stats. This project should be in the same spirit: real data, a real model, and findings I can defend in an interview.

## 2. The question

How much does each of these drive fan attention to an NFL game?
1. Who played: team brand, net of how good the team is and its market size
2. How good the game was: late drama
3. What was at stake: playoff leverage
4. When it aired: time slot and competing games

Then: can attention be predicted before kickoff?

Headline outputs:
- A brand premium leaderboard for all 32 teams, beyond market size, with uncertainty intervals
- What a dramatic finish is worth, in brand terms ("a 90th percentile finish is worth about as much as swapping an average team for the Steelers")
- Whether stakes matter once brand and time slot are accounted for
- The 10 games that most over delivered and the 10 that most under delivered against pre-game expectations
- Out-of-sample prediction accuracy on 2026 games, compared with a simple baseline
- My written predictions compared with what the data showed

Be honest. Report results that don't work as clearly as results that do.

## 3. How to run this session

- Build the whole project milestone by milestone without waiting for my approval between milestones.
- Stop and ask me only when:
  1. a required secret is missing and nothing else useful can be built without it,
  2. the M1 go or no-go check fails,
  3. a decision would change the question the project answers, or
  4. you reach the start of M5 (see the hypotheses step there).
- When you ask, give options and say which one you recommend.
- git init at the start and commit after each milestone with a clear message.
- Update PROGRESS.md after each milestone: what was built, key numbers, anything skipped, open questions.
- If you run low on context, update PROGRESS.md before stopping so the next session can continue from it.
- At the end, print a short summary: what was built, the headline results, and what is still blocked and why.

## 4. Code style (important)

I need to explain every line of this in interviews, and reading code is the part I'm still building up.
- Simple, readable Python a student would write. Prefer plain loops and clear pandas steps over clever one-liners.
- Descriptive names from the domain: home_team_leverage, late_swing, highlight_views, games_this_week. Never df, x, tmp, res, data2.
- Short functions. Comments explain why, not what.
- After each milestone, add a plain English section to docs/explained.md covering what was built, why it was built that way, and what an interviewer might ask about it.

## 5. Ground rules

- No leakage. Any feature used to predict a game before kickoff may only use information available before kickoff. Time-based splits only, never random splits across weeks.
- Cache everything. Save every raw download under data/raw/ and never refetch what is cached. Every script must rerun from the cache with no network.
- Reproducible. Fix random seeds. Every number in the report comes from a script, never typed by hand.
- Tests. Use pytest for every calculation that could be silently wrong: tiebreakers, leverage, drama, matching videos to games, baselines.
- Secrets and terms. Keys live in .env (gitignored). Never commit raw YouTube API data or keys. Commit code and aggregated results only. Read the YouTube API Services terms on storing data before designing storage.
- Credits. The README credits nflverse, Wikimedia pageviews and the YouTube Data API.
- Do not reference any company's internal projects anywhere in the repo.
- Regular season games only, 2021 through the current 2026 season.

## 6. Setup

- Python 3.11+. Dependencies: pandas, numpy, pyarrow, requests, python-dotenv, scipy, scikit-learn, statsmodels, pymc, matplotlib, pytest. R with the nflseedR package is optional, only to validate the simulator.
- .env holds YOUTUBE_API_KEY and WIKIMEDIA_CONTACT_EMAIL. Create .env.example with both names.
- If YOUTUBE_API_KEY is missing: don't stop. Build everything that doesn't need it (simulator, features, Wikipedia pulls), use Wikipedia lift as the main outcome for now, flag it in PROGRESS.md, and finish the YouTube parts once the key exists.
- If PyMC won't install, or a model takes over 20 minutes to fit, use the ridge model with a bootstrap over weeks as the main model, note it in PROGRESS.md, and keep going.

Suggested layout:
- Root: CLAUDE.md, PROGRESS.md, README.md, requirements.txt, .env.example, .gitignore
- data/raw/, data/processed/, data/reference/
- src/why_we_watch/ with modules: download, match_videos, elo, seeding, simulate, drama, features, models, report
- tests/
- docs/explained.md, docs/data_dictionary.md, docs/hypotheses.md
- results/results.json
- report/index.html

## 7. Data sources (already checked)

- nflverse play-by-play, one file per season, with win probability on every play:
  https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_{season}.parquet
  Useful columns: game_id, season, week, season_type, qtr, game_seconds_remaining, vegas_home_wp, total_home_score, total_away_score, order_sequence.
- nflverse schedules and results:
  https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv
  Columns include game_id, season, game_type (REG, WC, DIV, CON, SB), week, gameday, weekday, gametime, away_team, home_team, away_score, home_score, result (home minus away), location (Home or Neutral; Neutral marks international and other neutral-site games), overtime, home_moneyline, away_moneyline, spread_line, div_game, home_qb_name, away_qb_name, away_rest, home_rest.
  spread_line is positive when the home team is favored (checked: it correlates positively with result). Confirm the time zone of gametime before building time slots.
- YouTube Data API v3 (free key, 10,000 quota units a day): the official NFL channel's videos.
  - Use channels.list to get the uploads playlist, page through playlistItems.list (cheap in quota), then call videos.list in batches of 50 for statistics. Save the time of every snapshot.
  - YouTube reportedly limits a channel's uploads list to its most recent 20,000 videos, so it may not reach back to 2021. Check how far back it goes first. If it falls short, use playlists.list to find the channel's season or week highlight playlists. Use search.list with weekly date windows only as a last resort (it costs 100 units a call), spread across days to stay within quota.
  - Log which method found each video.
  - Keep only official full game highlight videos. Filter out Shorts, single plays, and condensed or extended versions.
  - YouTube changed public view counting on August 27, 2026, so view counts are only comparable within the same season-week.
- Wikimedia pageviews API (no key): daily per-article views on English Wikipedia, agent type user:
  https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/{article}/daily/{YYYYMMDD}/{YYYYMMDD}
  Send a descriptive User-Agent that includes WIKIMEDIA_CONTACT_EMAIL, as Wikimedia's policy asks, and keep the request rate polite.
- Public TV audiences for national games (M4). I enter these into a CSV myself from public ratings reports.

## 8. Milestones

Each milestone ends with a check. Don't move on until it passes, except where noted.

### M1. Data audit
- Download play-by-play and schedules for 2021 to 2026 into data/raw/.
- Find the official game highlight videos (section 7) and match each one to a game_id. Discover the title format from the data instead of assuming it. Handle duplicates and title variations, and log anything unmatched to a file.
- Pull Wikipedia daily pageviews for all 32 team articles over the same period. Resolve the correct article titles and handle renames (for example Washington's).
- Write results/m1_audit.md covering: how far back the uploads list reached and which fallback methods were used, highlight coverage per season (share of games with exactly one matched video), view count distribution, upload delay after kickoff, and a chart of three teams' pageviews with game days marked.
- Check (go or no-go): highlight coverage of at least 90% in every season. For 2026, only count completed weeks whose highlight video is at least 2 days old. If the check fails, stop and give me options.
- Tests: title matching on real examples, including tricky ones (neutral-site games, renamed teams).

### M2. Season simulator and playoff leverage
- Team strength: a simple Elo model updated game by game from past results only, with home field advantage (none at neutral sites) and regression toward the mean between seasons.
- Win chance for the game being scored: from the moneylines with the bookmaker margin removed when available, otherwise from spread_line with a normal model (fit the standard deviation on history). Future games inside the simulation use Elo.
- Seeding: 7 teams per conference (4 division winners, 3 wild cards) using the official NFL tiebreaking procedures through strength of schedule, then a coin flip (the same depth as nflseedR's tiebreaker_depth = 3). Handle two-team and multi-team ties separately, as the official rules do.
- Rank teams by win percentage, with ties counted as half a win, never by total wins. The 2022 Bills vs Bengals game was canceled: treat it as not played, so both teams played 16 games. Ties happened in 2021 and 2022. Add tests for both cases.
- Check that must pass: run the seeding code on the actual final results of 2021 to 2025 and reproduce every real playoff seed exactly. Write the comparison to results/m2_seed_check.md.
- Leverage: before each week, simulate the rest of the season 20,000 times with vectorized numpy. For each game that week, split the simulations by that game's outcome. Each team's leverage = P(make playoffs | win) minus P(make playoffs | lose). Compute division title leverage the same way.
- Validation: if R and nflseedR are available, compare playoff odds with nflseedR on the same inputs. They should agree within Monte Carlo error. Report the comparison or say why it was skipped.
- Speed target: one season-week of simulations in about 10 seconds or less.

### M3. One row per game
Build data/processed/games_table.parquet with one row per regular season game and every column documented in docs/data_dictionary.md.
- Who played: both teams, pregame Elo for both, records going in, market size (data/reference/team_markets.csv with its source written in the file), and star power.
- Star power: the starting quarterback's Wikipedia pageview baseline before the season. Starting quarterbacks come from home_qb_name and away_qb_name, spot-checked against the play-by-play. Resolve quarterback article titles through redirects and disambiguation pages (for example "Josh Allen (quarterback)"), and log every match you aren't sure of in data/reference/qb_title_matches.csv for me to review.
- Game quality (known only after the game): late swing, total swing, late favorite flips, score lead changes, final margin, overtime. Use the reference code in section 9.
- Stakes: both teams' playoff and division leverage, div_game, week.
- When it aired: slot (Thursday night, Sunday early, Sunday late, Sunday night, Monday night, international, holiday, Saturday, other) and the number of games kicking off in the same window.
- Streaming exclusive flag: games streamed on YouTube itself (for example the 2025 Week 1 game in Brazil) or on other streaming-only platforms. These are possible outliers.
- Pre-game buzz (known before kickoff): both teams' Wikipedia pageviews over the 3 days before the game compared with their baseline (median of the 28 days before, excluding game days).
- Outcomes: log highlight views, and Wikipedia lift (log views for both teams on the day after the game compared with their baseline).
- Check: no missing values in key columns without a logged reason, and a test that no pre-kickoff feature uses data from after kickoff.

### M4. Do the proxies track real TV audiences?
- Create a template at data/reference/tv_audiences.csv with columns game_id, viewers_millions, source_url.
- If I haven't filled it yet: write the analysis script, mark M4 as pending in PROGRESS.md, and continue to M5. Finish M4 once the CSV has at least 40 games.
- Analysis: within each season, the correlation of TV audience with highlight views and with Wikipedia lift. Report it honestly. If the proxies don't track TV audiences, say so clearly in the report.

### M5. Explanation model
- Hypotheses first: before fitting anything, create docs/hypotheses.md with one line per effect (brand, drama, stakes, slot, buzz) and stop to ask me to write my predictions there. Continue when I say go.
- Outcome: log highlight views. Repeat everything with Wikipedia lift as the outcome.
- Season-week fixed effects, so video age, time of season and the 2026 view counting change can't fake an effect. All games in the same week have videos of about the same age. Add a test that no view count comparison crosses season-weeks without the fixed effect.
- Team brand as a multi-membership random effect: each game carries the brand effects of both teams. Market size never changes within a team, so it can't be estimated next to a free team effect. Model each team's brand as (market size effect) + (the team's own premium), and report the market effect and "brand beyond market size" separately. Treat any other feature that never changes within a team the same way.
- Build it in PyMC. Also fit a ridge version (team indicators penalized, with the penalty chosen by time-blocked cross validation) as a cross-check. They should broadly agree; report where they don't. Use the PyMC fallback in section 6 if needed.
- Controls: pregame Elo for both teams, so brand is net of team quality; slot; star power.
- Effects of interest: drama, stakes and slot, each with intervals.
- Brand terms: translate the drama effect into a sentence of the form "moving a game from median to 90th percentile drama is worth about as much as swapping an average team for [team]'s brand."
- Robustness: drop Chiefs and Cowboys games; drop streaming exclusives; use Wikipedia lift as the outcome; use 2021 to 2024 only. Report whether the conclusions hold.

### M6. Prediction test on 2026 (the test that could fail)
- Train on 2021 to 2025 using only pre-kickoff features: brand estimates, Elo, stakes, slot, buzz, market, star power. No drama features.
- Baseline: each team's average attention in prior seasons plus slot.
- Test on 2026 weeks whose videos are at least 7 days old: Spearman rank correlation per week between predicted and actual attention (within a week the video ages match and the view counting rules are the same), plus top 3 hit rate. Report the model and the baseline side by side, with a bootstrap over weeks for the difference.
- Surprise games: actual minus predicted. Check whether surprises line up with drama. List the 10 biggest over and under deliverers.

### M7. Report
- Scripts write results/results.json with every number the report shows.
- report/index.html: one self-contained static page (inline CSS and JS, results embedded, no external data). Include the headline numbers, the brand leaderboard (beyond market size) with intervals, the market size effect, drama and stakes effects, the M4 proxy check, the prediction test, surprise games, my hypotheses compared with the results, and limits. Light background, clean, works on a phone.
- README.md: the question, data, method, findings, limits, how to rerun, and data credits.

## 9. Reference code: measuring drama

This comes from my earlier must-watch alert backtest, which used the same play-by-play data. Use it as the starting point for the drama features and give it tests.

```python
import numpy as np

FINISH_STARTS_AT_SECONDS_LEFT = 300  # 5:00 left in the 4th quarter


def measure_drama(game_plays):
    """game_plays: one game's play-by-play rows, sorted by order_sequence."""
    plays = game_plays.dropna(subset=["vegas_home_wp", "game_seconds_remaining", "qtr"])
    home_win_chance = plays["vegas_home_wp"].to_numpy(dtype=float)
    quarter = plays["qtr"].to_numpy(dtype=float)
    seconds_left = plays["game_seconds_remaining"].to_numpy(dtype=float)
    final_margin = plays["total_home_score"].iloc[-1] - plays["total_away_score"].iloc[-1]

    # After the last play, the home team's win chance becomes the actual result.
    final_result = 1.0 if final_margin > 0 else 0.0 if final_margin < 0 else 0.5
    chance_after_each_play = np.append(home_win_chance[1:], final_result)
    swing_per_play = np.abs(chance_after_each_play - home_win_chance)

    # The finish is the last 5:00 of the 4th quarter plus any overtime.
    in_finish = ((quarter == 4) & (seconds_left <= FINISH_STARTS_AT_SECONDS_LEFT)) | (quarter >= 5)

    # Count how many times the favorite changed during the finish.
    finish_chances = np.append(home_win_chance[in_finish], final_result)
    favored_side = np.sign(finish_chances - 0.5)
    favored_side = favored_side[favored_side != 0]
    late_favorite_flips = int(np.sum(favored_side[1:] != favored_side[:-1])) if len(favored_side) > 1 else 0

    return {
        "late_swing": float(swing_per_play[in_finish].sum()),
        "total_swing": float(swing_per_play.sum()),
        "late_favorite_flips": late_favorite_flips,
        "went_to_overtime": bool((quarter >= 5).any()),
        "final_margin": abs(float(final_margin)),
    }
```

## 10. Known traps

- View counts are snapshots that keep growing, and YouTube changed how it counts views on August 27, 2026. Season-week fixed effects and within-week comparisons handle both. Record when every snapshot was taken.
- The uploads list may stop short of 2021 (section 7). Use the fallbacks and log which method found each video.
- Highlight views are global, and a big TV audience could raise or lower highlight views. M4 checks this.
- Nielsen changed its measurement method for the 2025 season. Never compare raw TV numbers across seasons.
- Market size and any other team-constant feature can't sit next to a free team effect (M5).
- Win percentage, not wins: ties and the canceled 2022 Bills vs Bengals game (M2).
- Team renames and relocations, neutral-site games (which team is labeled home), postponed games.
- Streaming exclusives as outliers.
- Week 18 games where one team rests starters: stakes can be zero for one team and high for the other.
- YouTube API quota: cache aggressively, batch videos.list calls, and avoid search.list unless needed.

## 11. Definition of done

- M1 to M7 complete, or anything blocked is clearly marked in PROGRESS.md with the reason
- The seeding check reproduces the real 2021 to 2025 playoff seeds
- All tests pass and the full pipeline reruns from cache with no network
- report/index.html and README.md written, with every number coming from results/results.json
- My hypotheses are compared with the results in the report
- docs/explained.md covers every milestone in plain English
- No keys or raw YouTube data in the git history
