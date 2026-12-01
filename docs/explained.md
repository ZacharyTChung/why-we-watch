# Why We Watch, explained in plain English

One section per milestone: what was built, why it was built that way, and what an interviewer might ask.

## M1. Data audit

**What was built.** `src/why_we_watch/download.py` downloads the nflverse schedule (`games.csv`) and one play-by-play file per season for 2021-2026, plus daily English Wikipedia pageviews. Every download is saved under `data/raw/` and never fetched twice. Setting `WHY_WE_WATCH_OFFLINE=1` turns any missing file into an error instead of a download, which is how we prove the whole pipeline reruns without the internet. `scripts/m1_audit.py` writes `results/m1_audit.md`.

The YouTube side (`youtube.py`, `match_videos.py`) is written and tested but has not run, because there is no YouTube API key yet.

**Why it was built that way.**
- *Matching videos to games without assuming a title format.* The matcher finds the two team names anywhere in the title, reads "Week N" and the season if they are there, and then picks the game between those two teams that kicked off within six days before the upload. That way it works for the 2026 format ("Las Vegas Raiders vs Cleveland Browns Game Highlights | 2026 NFL Season Week 12", a real title from the channel), for older formats, and for neutral-site games where the "home" team in the data is just a label.
- *Longest names first.* "New York Giants" has to be read before "Giants". Otherwise "New York Giants vs. New York Jets" could come out as one team twice.
- *Renamed teams.* Washington was the "Washington Football Team" in 2021, so that name is listed as an alias. On Wikipedia the article moved on 2 Feb 2022. Views are logged under whichever title a reader used, so we add up the old and new titles.
- *Checking titles instead of trusting them.* The audit confirms each team's current article is live and not a redirect. It looks at Wikipedia's move log (the six teams with moves were all vandalism moves from 2006-2015 that were reverted), and it flags any lasting collapse in views that could mean a missed rename (none found). The first version of that check flagged Detroit and Seattle, but they were just the normal drop after a deep playoff run, so the check now compares 180 days after with the year before.
- *Polite to Wikimedia.* One request per second, backing off when the server says 429. The User-Agent describes the project and adds `WIKIMEDIA_CONTACT_EMAIL` when it is set.

**Interview questions to expect.**
- *Why Wikipedia pageviews as an attention measure?* It is free, daily, per team, and goes back years. Its weakness is that it measures curiosity on one website, mostly from English speakers, not viewing.
- *Why does the chart peak the day after the game?* Wikipedia days are UTC. A 4:25pm Eastern game ends after 7pm Eastern, which is already after midnight UTC for night games, and people look teams up after the game.
- *What happens if YouTube's uploads list does not reach 2021?* The plan is: uploads playlist first (1 quota unit per 50 videos), then the channel's season playlists, then weekly-window search only as a last resort (100 units a call). Each video records which method found it.

## M2. Season simulator and playoff leverage

**What was built.**
- `elo.py`: a team-strength rating updated after every game since 1999. The 1999-2020 games only warm the ratings up.
- `seeding.py`: the NFL's playoff seeding rules, with the official tiebreakers through strength of schedule.
- `simulate.py`: plays out the rest of a season 20,000 times before each week. For every game that week it measures how much winning versus losing changes each team's chance of making the playoffs (playoff leverage) and of winning its division (division leverage).
- `scripts/m2_seed_check.py` runs the seeding code on the real 2021-2025 final standings and compares it with the real seeds in `results/m2_seed_check.md`: **10 of 10 conference seedings match exactly.**

**Why it was built that way.**
- *One record table, many questions.* A season is stored as three 32x32 tables: wins, ties and games between every pair of teams. Head-to-head, division record, conference record, common games, strength of victory and strength of schedule are all just sums over rows and columns of those tables. So the same small functions serve both the real seasons and every simulated one.
- *Win percentage, not wins.* Ties count as half a win, and teams are ranked by percentage. That is what put 9-7-1 Pittsburgh above 9-8 Indianapolis in 2021. The canceled 2022 Bills vs Bengals game is simply missing, so both teams played 16 games. Both cases have tests.
- *Two-team and multi-team ties are different.* With three or more tied teams, head-to-head only counts as a "sweep" (one team beat all the others). When a step knocks some teams out, the procedure starts over with the teams left. A test builds a case where skipping that restart gives the wrong team. For wild cards, only the best-placed team from each division can take part in a tie.
- *Market odds for this week, Elo for later weeks.* The betting line is the best available guess for the game being scored. The moneylines (with the bookmaker's cut removed) are used first, then the spread (a normal model whose spread of outcomes, 13.3 points, was fit only on seasons before the one being scored). Later games use Elo, because betting lines for them don't exist yet.
- *Speed.* Each simulated season is seeded with the real tiebreakers. To stay at about 10 seconds a week, the simulator only works out who makes the playoffs, not the order of the seeds, and only runs tiebreakers when teams are actually tied.

**Simplifications to know about.**
- Simulated games never end in a tie (about 1 in 300 real games do).
- Elo ratings stay fixed for the rest of a simulated season, so the playoff odds are a little too confident.
- Leverage is 0 when a team's fate was already settled in all 20,000 runs.
- nflseedR could not be used for validation because R isn't installed. The exact seed reproduction and the per-step tiebreaker tests stand in for it.

**Interview questions to expect.**
- *What is leverage, in one sentence?* How much a single game moves a team's playoff chances: P(playoffs if they win) minus P(playoffs if they lose).
- *Why not just use "games back" or standings?* Leverage accounts for the schedule left, the tiebreakers and the strength of every other contender at once.
- *How do you know the tiebreakers are right?* They reproduce every real seed from 2021-2025, including the three-way 2023 NFC tie for the 1 seed, and each step has a hand-built test.
- *What about Week 18 teams resting starters?* Leverage is computed per team, so a game can be zero for one side and huge for the other. That is exactly the "one team has nothing to play for" case.

## M3. One row per game

**What was built.** `src/why_we_watch/features.py` and `scripts/m3_build_games_table.py` build `data/processed/games_table.parquet`: 1,537 completed regular season games (2021 through 2026 Week 12) with every column described in `docs/data_dictionary.md`. `scripts/m3_quarterbacks.py` finds each starting quarterback's Wikipedia article and their preseason pageviews. `scripts/build_team_markets.py` writes metro populations from the Census.

**Why it was built that way.**
- *Every column is tagged "pre" or "post" kickoff.* Drama and the outcomes are post. Everything used for prediction is pre. A test blows up all pageviews from game day onward and checks that buzz and baselines don't move by even one decimal place.
- *Baseline = median of the 28 days before, skipping game days.* The median ignores one-off spikes. Skipping the team's game days and the day after keeps last week's game from inflating the "normal" level.
- *Two days, not one, because days are UTC.* Wikipedia counts days in UTC. A Sunday night game ends around 4am UTC, so its live finish lands on the next UTC day, while a 1pm game's finish lands on game day itself. The original "day after" outcome therefore counted the finish for night games only. That inflates night slots, and worse, it means drama (which happens in the finish) is measured for some games and not others. So the main Wikipedia outcome, `wiki_lift`, averages game day and the day after. The one-day version is kept as `wiki_lift_one_day`, and drama and slot are reported on both. On the one-day version, night slots are about 1.1 log points above Sunday early; on the two-day version the gap is about half that.
- *Star power is the quarterback's fame before the season.* Median Wikipedia views over the 60 days before the opener, so it can't be inflated by what happens during the season. 129 quarterbacks were matched; disambiguation pages like "Josh Allen" are handled by trying "(American football)" and "(quarterback)" titles first and requiring the article's opening to say "quarterback". Two names in nflverse were typos ("Justin Herbery", "Taysom Kyler Murray"). They are fixed in `data/reference/qb_name_fixes.csv`, with the play-by-play as evidence.
- *Spot check of starters.* In 95% of team-games, the listed starter also threw the most passes. The rest are mostly starters hurt or benched mid-game. The listed starter is kept, because that is who people expected to watch.
- *Market size from the Census.* Metro population is a clean, citable number. Teams that share a metro (Giants and Jets, Rams and Chargers) each get the full metro.
- *Slots.* International and holiday games are classified first, because a 9:30am London game isn't really "Sunday early". Two neutral-site games were moved inside the US by weather (a hurricane in 2021, a snowstorm in 2022) and are not "international".

- *Three ways to measure Wikipedia attention, because they answer different questions.*
  - **Raw views** (`wiki_views_total`): how many people read the two teams' pages. Big brands win automatically, even on days with no game.
  - **Lift** (`wiki_lift`): the log of game views over each team's own normal. It measures the *surge*. Dividing by the baseline removes most of the brand, so a brand effect estimated on lift would mean "Dallas fans surge more than Dallas fans usually read", not "Dallas games draw more attention". It is kept as the surge outcome for drama and stakes.
  - **Excess views** (`wiki_excess`, main): extra readers above each team's normal, in raw counts, added over both teams. It keeps brand (a Cowboys game adds more extra readers than a Jaguars game with the same percentage surge) but removes everyday traffic that isn't about the game.
- *The asinh transform.* Excess views are counts with a long right tail (median 5,500 extra views a day, max 42,800), so a few huge games would dominate a plain regression. The usual fix is a log, but an excess can in principle be negative (a quiet week, or a game nobody cared about), and log(negative) does not exist. asinh(z) = log(z + sqrt(z^2 + 1)) works for any number:
  - It is symmetric: asinh(-z) = -asinh(z).
  - Near zero it is almost a straight line (asinh(z) is about z).
  - For big z it is almost a log (asinh(z) is about log(2z)), so a model coefficient reads roughly like a percentage change for typical games.
  - We use asinh(excess / 2,100), where 2,100 is about a team's median daily baseline. That number sets where "straight line" turns into "log": an excess smaller than about one normal day of views is treated nearly linearly, bigger ones on a log scale.
  - In 2021-2026 no game actually has negative excess (game days always beat the baseline), so here it behaves like a log of the scaled excess. asinh is still the safe choice, because it never breaks on new data.

**Interview questions to expect.**
- *Why not log(excess + constant)?* The constant is arbitrary and changes the answer for small values. asinh handles zero and negatives without one, and the only choice, the scale, has a meaning (one typical day of views).
- *How do you know there is no leakage?* Every pre-kickoff Wikipedia feature uses only days that end by 00:00 UTC on game day, earlier than any kickoff, and the corruption test proves it.
- *Why is Wikipedia lift a ratio to the team's own baseline?* So that a big-brand team's everyday traffic doesn't count as game attention. Brand still shows up: Dallas, Green Bay and Kansas City have the highest average lift.

## M4. Do the proxies track real TV audiences?

**What was built.** `data/reference/tv_audiences.csv` has 73 national-window 2025 games: Thursday, Sunday and Monday night, holidays, Saturdays, international and streaming exclusives. Claude collected them from network press releases, NFL Media and Nielsen-quoting trade reports. Every row has a source_url and the exact quote, and 10 random rows are flagged for Zach to spot-check. `scripts/m4_tv_proxy_check.py` computes the Spearman rank correlation between TV viewers and each attention proxy.

**Result (2025, 68 like-for-like games, Spearman with 95% bootstrap intervals).**

| Proxy | As measured | Slot average removed |
|---|---|---|
| Raw views | 0.48 [0.25, 0.67] | 0.40 [0.16, 0.65] |
| Excess views | 0.45 [0.22, 0.65] | 0.37 [0.11, 0.61] |
| Two-day lift | 0.37 [0.11, 0.58] | 0.24 [-0.05, 0.48] |
| One-day lift | 0.30 [0.02, 0.54] | 0.17 [-0.14, 0.46] |

- Every Wikipedia measure tracks TV audiences, but only moderately.
- With 68 games, the gaps between measures are **within noise**: every paired difference from raw views has a 95% interval that includes zero.
- The ordering is consistent, though: raw is about the same as excess, both are above two-day lift, and two-day lift is above one-day lift.
- Once slot is removed, the two lifts' intervals reach below zero. Lift is the weakest guide to which games inside the same slot drew bigger audiences, which is the comparison the models make.
- Excess views was not clearly worse than raw views, so by Zach's rule it is the main Wikipedia outcome.
- YouTube highlight views get the same table once the key works.

**Why removing the slot average matters.** Night and holiday games draw bigger TV audiences and bigger Wikipedia spikes simply because of when they air. The plain correlation partly just says "both know Thanksgiving is big". The models compare games with slot controlled, so the slot-adjusted column is the honest test of whether a proxy tells games in the same slot apart.

**Why it was built that way.**
- *One season only.* Nielsen changed to "Big Data + Panel" for 2025, so earlier numbers aren't comparable.
- *Like-for-like rows only for the main number.* On ESPN doubleheader nights the press release sometimes gives one network's audience, not the game's total. Those 5 rows are kept but flagged.
- *Rank correlation.* A few huge holiday games (57.2 million for Chiefs-Cowboys on Thanksgiving) would dominate a plain correlation.

**Interview questions to expect.**
- *Is 0.37 good?* It is a real but loose link. Wikipedia lift is a proxy for interest, not a measure of viewing. That is why M5 checks whether the main conclusions hold on both proxies.
- *Mixed measurement bases?* Even within 2025, some figures include streaming and some exclude home-market broadcast (NFL Network's international games). Ranks soften this but don't remove it. It is listed in the limits.
