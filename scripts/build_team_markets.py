"""Build data/reference/team_markets.csv: each team's home metro population.

Source: US Census Bureau, Population Estimates Program, Vintage 2024,
metropolitan statistical area totals (cbsa-est2024-alldata.csv), column
POPESTIMATE2024. Teams that share a metro (Giants and Jets, Rams and Chargers)
both get the full metro population, because both sell to the whole market.
The 49ers are placed in the San Francisco-Oakland metro (their stadium sits in
the San Jose metro next door, but the team markets itself to the whole Bay Area).
"""

import pandas as pd

from why_we_watch import download, paths

CENSUS_URL = ("https://www2.census.gov/programs-surveys/popest/datasets/2020-2024/"
              "metro/totals/cbsa-est2024-alldata.csv")

# team: Census CBSA code of its home metro area
TEAM_METRO_CODE = {
    "NYG": 35620, "NYJ": 35620, "LA": 31080, "LAC": 31080, "CHI": 16980, "DAL": 19100,
    "HOU": 26420, "WAS": 47900, "PHI": 37980, "MIA": 33100, "ATL": 12060, "NE": 14460,
    "ARI": 38060, "SF": 41860, "DET": 19820, "SEA": 42660, "MIN": 33460, "TB": 45300,
    "DEN": 19740, "BAL": 12580, "CAR": 16740, "PIT": 38300, "CIN": 17140, "KC": 28140,
    "LV": 29820, "CLE": 17410, "IND": 26900, "TEN": 34980, "JAX": 27260, "NO": 35380,
    "BUF": 15380, "GB": 24580,
}


def main():
    census_path = download.download_file(CENSUS_URL, paths.CENSUS_DIR / "cbsa-est2024-alldata.csv")
    census = pd.read_csv(census_path, encoding="latin-1")
    metros = census[census["LSAD"] == "Metropolitan Statistical Area"].set_index("CBSA")
    rows = []
    for team_abbr, metro_code in sorted(TEAM_METRO_CODE.items()):
        rows.append({
            "team": team_abbr,
            "metro_code": metro_code,
            "metro_name": metros.loc[metro_code, "NAME"],
            "metro_population_2024": int(metros.loc[metro_code, "POPESTIMATE2024"]),
        })
    markets = pd.DataFrame(rows)
    save_path = paths.REFERENCE_DIR / "team_markets.csv"
    with open(save_path, "w") as output:
        output.write("# Source: US Census Bureau, Population Estimates Program, Vintage 2024, metro area totals,\n")
        output.write(f"# {CENSUS_URL} (column POPESTIMATE2024). Built by scripts/build_team_markets.py.\n")
        markets.to_csv(output, index=False)
    print(markets.to_string())


if __name__ == "__main__":
    main()
