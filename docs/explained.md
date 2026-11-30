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
