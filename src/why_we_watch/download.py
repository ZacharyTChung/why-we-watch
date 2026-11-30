"""Every network download in the project goes through this file.

Rule: a file that is already in data/raw/ is never downloaded again. Set the
environment variable WHY_WE_WATCH_OFFLINE=1 to make any missing file an error
instead of a download, which proves the pipeline reruns from the cache.
"""

import hashlib
import json
import os
import time
from urllib.parse import quote

import requests
from dotenv import load_dotenv

from why_we_watch import paths

load_dotenv(paths.PROJECT_ROOT / ".env")

NFLVERSE_PBP_URL = (
    "https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_{season}.parquet"
)
NFLVERSE_GAMES_URL = "https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv"

PAGEVIEWS_URL = (
    "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/"
    "all-access/user/{article}/daily/{start}/{end}"
)
WIKIPEDIA_API_URL = "https://en.wikipedia.org/w/api.php"

# One fixed window for every pageview pull, so cached files never need extending
# by accident. It starts early enough for preseason baselines before 2021.
PAGEVIEWS_START = "20210501"
PAGEVIEWS_END = "20261129"

# Days after the main window that games still need (the day after the 2026-11-29
# games). They are fetched as a separate, small file that is only cached once
# the API has published every day in it, so a run made before the data exists
# simply tries again next time instead of caching an empty answer.
PAGEVIEWS_EXTENSION_START = "20261130"
PAGEVIEWS_EXTENSION_END = "20261130"

SECONDS_BETWEEN_WIKIMEDIA_CALLS = 1.0
MAX_RETRIES = 6


class MissingFromCache(Exception):
    pass


def is_offline():
    return os.environ.get("WHY_WE_WATCH_OFFLINE") == "1"


def wikimedia_user_agent():
    """Wikimedia asks automated clients to say who they are and how to reach them."""
    contact_email = os.environ.get("WIKIMEDIA_CONTACT_EMAIL", "").strip()
    if contact_email:
        return f"why-we-watch-research/0.1 (student sports analytics research; {contact_email})"
    return "why-we-watch-research/0.1 (student sports analytics research project; python-requests)"


def polite_get(url, params=None, headers=None):
    """GET with a pause after every call and backoff when the server says slow down (429)."""
    wait_seconds = 5
    for _attempt in range(MAX_RETRIES):
        response = requests.get(url, params=params, headers=headers, timeout=120)
        time.sleep(SECONDS_BETWEEN_WIKIMEDIA_CALLS)
        if response.status_code != 429:
            return response
        retry_after = response.headers.get("Retry-After", "")
        time.sleep(int(retry_after) if retry_after.isdigit() else wait_seconds)
        wait_seconds = wait_seconds * 2
    response.raise_for_status()
    return response


def download_file(url, save_path, headers=None):
    """Download url to save_path unless save_path already exists."""
    if save_path.exists():
        return save_path
    if is_offline():
        raise MissingFromCache(f"{save_path} is not cached and offline mode is on")
    save_path.parent.mkdir(parents=True, exist_ok=True)
    response = requests.get(url, headers=headers, timeout=120)
    response.raise_for_status()
    # Write to a temporary name first so a crash never leaves half a file in the cache.
    partial_path = save_path.with_suffix(save_path.suffix + ".partial")
    partial_path.write_bytes(response.content)
    partial_path.rename(save_path)
    return save_path


def download_nflverse():
    games_path = download_file(NFLVERSE_GAMES_URL, paths.NFLVERSE_DIR / "games.csv")
    pbp_paths = []
    for season in paths.SEASONS:
        url = NFLVERSE_PBP_URL.format(season=season)
        pbp_paths.append(download_file(url, paths.NFLVERSE_DIR / f"play_by_play_{season}.parquet"))
    return games_path, pbp_paths


def safe_file_name(text):
    """Article titles can contain '/', quotes and accents, so name files by a hash."""
    readable_part = "".join(ch if ch.isalnum() else "_" for ch in text)[:60]
    short_hash = hashlib.sha1(text.encode("utf-8")).hexdigest()[:10]
    return f"{readable_part}_{short_hash}"


def fetch_pageviews(article_title):
    """Daily user pageviews for one English Wikipedia article over the fixed window.

    Returns a dict of {"YYYY-MM-DD": views}. Days with no views are missing from
    the API's answer, so callers should treat a missing day as zero.
    """
    cache_path = paths.WIKIPEDIA_DIR / "pageviews" / f"{safe_file_name(article_title)}.json"
    if not cache_path.exists():
        if is_offline():
            raise MissingFromCache(f"pageviews for {article_title!r} are not cached")
        article_in_url = quote(article_title.replace(" ", "_"), safe="")
        url = PAGEVIEWS_URL.format(article=article_in_url, start=PAGEVIEWS_START, end=PAGEVIEWS_END)
        response = polite_get(url, headers={"User-Agent": wikimedia_user_agent()})
        if response.status_code == 404:
            # 404 means the article had no views at all in the window (or does not exist).
            items = []
        else:
            response.raise_for_status()
            items = response.json()["items"]
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps({"article": article_title, "items": items}))

    cached = json.loads(cache_path.read_text())
    views_by_day = {}
    for item in cached["items"]:
        timestamp = item["timestamp"]  # like "2026112500"
        day = f"{timestamp[0:4]}-{timestamp[4:6]}-{timestamp[6:8]}"
        views_by_day[day] = item["views"]
    return views_by_day


def fetch_pageviews_extension(article_title):
    """Views for the extension days, or {} if they are not published yet.

    Offline, a missing extension file is skipped (not an error): it only means
    those days had not been published when the cache was last filled.
    """
    cache_path = (paths.WIKIPEDIA_DIR / "pageviews_extension"
                  / f"{safe_file_name(article_title)}_{PAGEVIEWS_EXTENSION_START}_{PAGEVIEWS_EXTENSION_END}.json")
    if cache_path.exists():
        items = json.loads(cache_path.read_text())["items"]
    elif is_offline():
        return {}
    else:
        article_in_url = quote(article_title.replace(" ", "_"), safe="")
        url = PAGEVIEWS_URL.format(article=article_in_url, start=PAGEVIEWS_EXTENSION_START,
                                   end=PAGEVIEWS_EXTENSION_END)
        response = polite_get(url, headers={"User-Agent": wikimedia_user_agent()})
        if response.status_code == 404:
            return {}
        response.raise_for_status()
        items = response.json()["items"]
        published_days = {item["timestamp"][:8] for item in items}
        if PAGEVIEWS_EXTENSION_END in published_days:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(json.dumps({"article": article_title, "items": items}))
        else:
            return {}  # not complete yet: use nothing, try again on the next run
    views_by_day = {}
    for item in items:
        timestamp = item["timestamp"]
        views_by_day[f"{timestamp[0:4]}-{timestamp[4:6]}-{timestamp[6:8]}"] = item["views"]
    return views_by_day


def wikipedia_api(params):
    """Call the MediaWiki API with caching. Used to resolve article titles."""
    request_params = dict(params)
    request_params["format"] = "json"
    request_params["formatversion"] = "2"
    cache_key = json.dumps(request_params, sort_keys=True)
    cache_path = paths.WIKIPEDIA_DIR / "api" / f"{safe_file_name(cache_key)}.json"
    if cache_path.exists():
        return json.loads(cache_path.read_text())
    if is_offline():
        raise MissingFromCache(f"Wikipedia API call {cache_key} is not cached")
    response = polite_get(WIKIPEDIA_API_URL, params=request_params,
                          headers={"User-Agent": wikimedia_user_agent()})
    response.raise_for_status()
    answer = response.json()
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(answer))
    return answer


if __name__ == "__main__":
    download_nflverse()
    print("nflverse files are cached in", paths.NFLVERSE_DIR)
