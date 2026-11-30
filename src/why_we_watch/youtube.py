"""Find the NFL channel's highlight videos and snapshot their view counts.

Storage and terms: the YouTube API Services Developer Policies say API data
(titles, statistics) may not be stored for more than 30 days without being
refreshed. So:
- raw API answers live only in data/raw/youtube/ (gitignored, never committed),
- every snapshot records when it was taken (fetched_at_utc),
- only aggregated model results are committed.
Run `refresh_statistics()` again to renew a snapshot older than 30 days.

Quota (10,000 units a day): channels.list, playlistItems.list and videos.list
cost 1 unit per call; search.list costs 100, so it is only a last resort.
"""

import json
import os
from datetime import datetime, timezone

import pandas as pd
import requests

from why_we_watch import download, paths

NFL_CHANNEL_ID = "UCDVYQ4Zhbm3S2dlz7P1GBDg"
API_URL = "https://www.googleapis.com/youtube/v3/{endpoint}"


def api_key():
    key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    if not key:
        raise RuntimeError("YOUTUBE_API_KEY is not set in .env")
    return key


def has_api_key():
    return bool(os.environ.get("YOUTUBE_API_KEY", "").strip())


def call_api(endpoint, params, cache_name):
    """One cached API call. cache_name identifies the answer on disk."""
    cache_path = paths.YOUTUBE_DIR / endpoint / f"{cache_name}.json"
    if cache_path.exists():
        return json.loads(cache_path.read_text())
    if download.is_offline():
        raise download.MissingFromCache(f"YouTube {endpoint} {cache_name} is not cached")
    request_params = dict(params)
    request_params["key"] = api_key()
    response = requests.get(API_URL.format(endpoint=endpoint), params=request_params, timeout=60)
    response.raise_for_status()
    answer = response.json()
    answer["fetched_at_utc"] = datetime.now(timezone.utc).isoformat()
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(answer))
    return answer


def uploads_playlist_id():
    answer = call_api("channels", {"part": "contentDetails", "id": NFL_CHANNEL_ID}, "nfl_channel")
    return answer["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]


def list_playlist_videos(playlist_id, found_by):
    """Page through a playlist. Each page is cached, so a rerun costs no quota."""
    videos = []
    page_token = ""
    page_number = 0
    while True:
        params = {"part": "snippet", "playlistId": playlist_id, "maxResults": 50}
        if page_token:
            params["pageToken"] = page_token
        answer = call_api("playlistItems", params, f"{playlist_id}_page_{page_number:04d}")
        for item in answer.get("items", []):
            snippet = item["snippet"]
            videos.append({
                "video_id": snippet["resourceId"]["videoId"],
                "title": snippet["title"],
                "published_at": snippet["publishedAt"],
                "found_by": found_by,
            })
        page_token = answer.get("nextPageToken", "")
        page_number += 1
        if not page_token:
            break
    return pd.DataFrame(videos)


def parse_iso_duration(duration_text):
    """'PT12M34S' -> 754 seconds."""
    hours = minutes = seconds = 0
    number = ""
    for character in duration_text.replace("PT", ""):
        if character.isdigit():
            number += character
        elif character == "H":
            hours, number = int(number), ""
        elif character == "M":
            minutes, number = int(number), ""
        elif character == "S":
            seconds, number = int(number), ""
    return hours * 3600 + minutes * 60 + seconds


def fetch_statistics(video_ids, snapshot_name):
    """videos.list in batches of 50 (one quota unit per batch)."""
    rows = []
    for batch_start in range(0, len(video_ids), 50):
        batch = video_ids[batch_start: batch_start + 50]
        answer = call_api(
            "videos",
            {"part": "statistics,contentDetails", "id": ",".join(batch)},
            f"{snapshot_name}_batch_{batch_start // 50:04d}",
        )
        for item in answer.get("items", []):
            rows.append({
                "video_id": item["id"],
                "view_count": int(item["statistics"].get("viewCount", 0)),
                "duration_seconds": parse_iso_duration(item["contentDetails"]["duration"]),
                "fetched_at_utc": answer["fetched_at_utc"],
            })
    return pd.DataFrame(rows)


def collect_highlight_candidates():
    """Step 1: the uploads playlist. The audit reports how far back it reaches;
    fallbacks (season playlists, weekly search) are added only if it falls short."""
    uploads = list_playlist_videos(uploads_playlist_id(), found_by="uploads_playlist")
    is_highlight = uploads["title"].str.contains("Highlights", case=False)
    return uploads, uploads[is_highlight].reset_index(drop=True)
