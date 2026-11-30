# M1 data audit

Data frozen on 2026-11-30. Written by `scripts/m1_audit.py`.

## Games (nflverse)

| Season | Regular season games | Completed |
|---|---|---|
| 2021 | 272 | 272 |
| 2022 | 271 | 271 |
| 2023 | 272 | 272 |
| 2024 | 272 | 272 |
| 2025 | 272 | 272 |
| 2026 | 272 | 178 |

2022 has 271 games because the Bills vs Bengals game was canceled. `gametime` is US Eastern time (London games are listed at 09:30).

## Highlight videos (YouTube)

**Not run: YOUTUBE_API_KEY is missing from .env.** The fetching code (`src/why_we_watch/youtube.py`) and the title matcher (`src/why_we_watch/match_videos.py`, tested on real title formats) are ready. Once the key is added, rerun `python scripts/m1_audit.py` to fill in: how far back the uploads list reaches, fallbacks used, coverage per season, view count distribution and upload delay.

Go/no-go check (>= 90% coverage every season): **not run yet**. Until it runs, the project uses Wikipedia lift as its main outcome (CLAUDE.md section 6).

## Wikipedia team pageviews

Daily English Wikipedia user views for all 32 team articles, 20210501 to 20261129.

Title check (current title must be a real article, not a redirect; former titles are summed):

| team   | current_title         | article_exists   | current_title_is_redirect   |   moves_away_logged | latest_move_away   | former_titles_summed     | move_log                                                        |
|:-------|:----------------------|:-----------------|:----------------------------|--------------------:|:-------------------|:-------------------------|:----------------------------------------------------------------|
| ARI    | Arizona Cardinals     | True             | False                       |                   1 | 2009-02-01         |                          |                                                                 |
| ATL    | Atlanta Falcons       | True             | False                       |                   0 |                    |                          |                                                                 |
| BAL    | Baltimore Ravens      | True             | False                       |                   0 |                    |                          |                                                                 |
| BUF    | Buffalo Bills         | True             | False                       |                   0 |                    |                          |                                                                 |
| CAR    | Carolina Panthers     | True             | False                       |                   0 |                    |                          |                                                                 |
| CHI    | Chicago Bears         | True             | False                       |                   0 |                    |                          |                                                                 |
| CIN    | Cincinnati Bengals    | True             | False                       |                   0 |                    |                          |                                                                 |
| CLE    | Cleveland Browns      | True             | False                       |                   0 |                    |                          |                                                                 |
| DAL    | Dallas Cowboys        | True             | False                       |                   2 | 2009-10-16         |                          |                                                                 |
| DEN    | Denver Broncos        | True             | False                       |                   0 |                    |                          |                                                                 |
| DET    | Detroit Lions         | True             | False                       |                   0 |                    |                          |                                                                 |
| GB     | Green Bay Packers     | True             | False                       |                   0 |                    |                          |                                                                 |
| HOU    | Houston Texans        | True             | False                       |                   1 | 2007-02-15         |                          |                                                                 |
| IND    | Indianapolis Colts    | True             | False                       |                   0 |                    |                          |                                                                 |
| JAX    | Jacksonville Jaguars  | True             | False                       |                   0 |                    |                          |                                                                 |
| KC     | Kansas City Chiefs    | True             | False                       |                   0 |                    |                          |                                                                 |
| LA     | Los Angeles Rams      | True             | False                       |                   0 |                    |                          |                                                                 |
| LAC    | Los Angeles Chargers  | True             | False                       |                   0 |                    |                          |                                                                 |
| LV     | Las Vegas Raiders     | True             | False                       |                   0 |                    |                          |                                                                 |
| MIA    | Miami Dolphins        | True             | False                       |                   0 |                    |                          |                                                                 |
| MIN    | Minnesota Vikings     | True             | False                       |                   0 |                    |                          |                                                                 |
| NE     | New England Patriots  | True             | False                       |                   0 |                    |                          |                                                                 |
| NO     | New Orleans Saints    | True             | False                       |                   0 |                    |                          |                                                                 |
| NYG    | New York Giants       | True             | False                       |                   1 | 2006-11-28         |                          |                                                                 |
| NYJ    | New York Jets         | True             | False                       |                   2 | 2015-05-28         |                          |                                                                 |
| PHI    | Philadelphia Eagles   | True             | False                       |                   0 |                    |                          |                                                                 |
| PIT    | Pittsburgh Steelers   | True             | False                       |                   0 |                    |                          |                                                                 |
| SEA    | Seattle Seahawks      | True             | False                       |                   0 |                    |                          |                                                                 |
| SF     | San Francisco 49ers   | True             | False                       |                   1 | 2014-05-07         |                          |                                                                 |
| TB     | Tampa Bay Buccaneers  | True             | False                       |                   0 |                    |                          |                                                                 |
| TEN    | Tennessee Titans      | True             | False                       |                   0 |                    |                          |                                                                 |
| WAS    | Washington Commanders | True             | False                       |                   0 |                    | Washington Football Team | Washington Football Team -> Washington Commanders on 2022-02-02 |

Teams whose current title was ever moved away in the log: ARI, DAL, HOU, NYG, NYJ, SF. Latest such move: 2015-05-28. Moves inside the study window: 0. Every current title is a live article (not a redirect), so older moves were reverted and need no extra titles.

Lasting drops in views (possible missed renames): none


Total team-article views by calendar year:

- 2021: 18,304,754
- 2022: 33,018,837
- 2023: 31,169,912
- 2024: 32,608,998
- 2025: 31,112,001
- 2026: 25,031,246

![pageviews chart](m1_pageviews_chart.png)
