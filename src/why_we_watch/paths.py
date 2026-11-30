"""Where every file in the project lives, so no script hard-codes a path."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
REFERENCE_DIR = DATA_DIR / "reference"

NFLVERSE_DIR = RAW_DIR / "nflverse"
WIKIPEDIA_DIR = RAW_DIR / "wikipedia"
YOUTUBE_DIR = RAW_DIR / "youtube"
CENSUS_DIR = RAW_DIR / "census"

RESULTS_DIR = PROJECT_ROOT / "results"
REPORT_DIR = PROJECT_ROOT / "report"
DOCS_DIR = PROJECT_ROOT / "docs"

FIRST_SEASON = 2021
CURRENT_SEASON = 2026
SEASONS = list(range(FIRST_SEASON, CURRENT_SEASON + 1))

# The day this project's data was frozen. Anything "recent" is judged against this
# date instead of the computer clock, so reruns from the cache give the same answer.
DATA_FREEZE_DATE = "2026-11-30"
