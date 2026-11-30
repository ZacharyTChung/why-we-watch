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
