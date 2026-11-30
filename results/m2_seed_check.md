# M2 seed check

The seeding code (`src/why_we_watch/seeding.py`) run on each season's real final results, compared with the real playoff seeds. Written by `scripts/m2_seed_check.py`.

| Season | Conf | Our seeds 1-7 | Real seeds 1-7 | Match |
|---|---|---|---|---|
| 2021 | AFC | TEN KC BUF CIN LV NE PIT | TEN KC BUF CIN LV NE PIT | yes |
| 2021 | NFC | GB TB DAL LA ARI SF PHI | GB TB DAL LA ARI SF PHI | yes |
| 2022 | AFC | KC BUF CIN JAX LAC BAL MIA | KC BUF CIN JAX LAC BAL MIA | yes |
| 2022 | NFC | PHI SF MIN TB DAL NYG SEA | PHI SF MIN TB DAL NYG SEA | yes |
| 2023 | AFC | BAL BUF KC HOU CLE MIA PIT | BAL BUF KC HOU CLE MIA PIT | yes |
| 2023 | NFC | SF DAL DET TB PHI LA GB | SF DAL DET TB PHI LA GB | yes |
| 2024 | AFC | KC BUF BAL HOU LAC PIT DEN | KC BUF BAL HOU LAC PIT DEN | yes |
| 2024 | NFC | DET PHI TB LA MIN WAS GB | DET PHI TB LA MIN WAS GB | yes |
| 2025 | AFC | DEN NE JAX PIT HOU BUF LAC | DEN NE JAX PIT HOU BUF LAC | yes |
| 2025 | NFC | SEA CHI PHI CAR LA SF GB | SEA CHI PHI CAR LA SF GB | yes |

**10 of 10 conference seedings reproduced exactly.**

## nflseedR comparison

Skipped: R is not installed on this machine, so nflseedR could not be run. The simulator is instead checked by the exact seed reproduction above and by unit tests of each tiebreaker step.

## Playoff leverage by week (all seasons, one row per team-game)

Leverage = P(make playoffs | win) - P(make playoffs | lose), from 20,000 simulations before each week.

| Week | Mean | Max |
|---|---|---|
| 1 | 0.145 | 0.231 |
| 2 | 0.137 | 0.226 |
| 3 | 0.129 | 0.282 |
| 4 | 0.128 | 0.254 |
| 5 | 0.123 | 0.247 |
| 6 | 0.125 | 0.315 |
| 7 | 0.122 | 0.277 |
| 8 | 0.117 | 0.342 |
| 9 | 0.111 | 0.287 |
| 10 | 0.108 | 0.324 |
| 11 | 0.100 | 0.340 |
| 12 | 0.113 | 0.459 |
| 13 | 0.113 | 0.414 |
| 14 | 0.120 | 0.482 |
| 15 | 0.123 | 0.581 |
| 16 | 0.106 | 0.501 |
| 17 | 0.118 | 0.652 |
| 18 | 0.132 | 1.000 |

Team-games where leverage is undefined (a side never happened in 20,000 runs): 0. These are set to 0 in the games table, because a team that is certain of its fate has nothing at stake.
