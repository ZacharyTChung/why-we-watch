"""Wikipedia pageviews for teams and quarterbacks, plus article title resolution."""

import pandas as pd

from why_we_watch import download, paths, teams


def daily_views_for_titles(article_titles, include_extension=False):
    """Add up daily views across several titles of the same article.

    Returns a Series indexed by date covering the full pull window, with days
    the API left out filled with 0 (the API omits days with no views).
    include_extension adds the few days after the main window (see
    download.PAGEVIEWS_EXTENSION_*) once they are published; until then those
    days are left missing (NaN), not zero, so no one mistakes them for no views.
    """
    all_days = pd.date_range(
        pd.Timestamp(download.PAGEVIEWS_START), pd.Timestamp(download.PAGEVIEWS_END), freq="D"
    )
    total_views = pd.Series(0.0, index=all_days)
    for title in article_titles:
        views_by_day = download.fetch_pageviews(title)
        title_views = pd.Series(views_by_day, dtype=float)
        title_views.index = pd.to_datetime(title_views.index)
        total_views = total_views.add(title_views.reindex(all_days, fill_value=0.0), fill_value=0.0)

    if include_extension:
        extension_days = pd.date_range(pd.Timestamp(download.PAGEVIEWS_EXTENSION_START),
                                       pd.Timestamp(download.PAGEVIEWS_EXTENSION_END), freq="D")
        extension_total = pd.Series(float("nan"), index=extension_days)
        for title in article_titles:
            views_by_day = download.fetch_pageviews_extension(title)
            if not views_by_day:
                continue
            title_views = pd.Series(views_by_day, dtype=float)
            title_views.index = pd.to_datetime(title_views.index)
            extension_total = extension_total.fillna(0.0).add(
                title_views.reindex(extension_days, fill_value=0.0), fill_value=0.0)
        total_views = pd.concat([total_views, extension_total])
    return total_views


def team_daily_views():
    """One column per team, one row per day."""
    columns = {}
    for team_abbr in teams.ALL_TEAMS:
        columns[team_abbr] = daily_views_for_titles(teams.WIKIPEDIA_TITLES[team_abbr], include_extension=True)
    team_views = pd.DataFrame(columns)
    team_views.index.name = "date"
    return team_views


def check_team_titles():
    """Confirm each current title is a real article (not a redirect) and list
    any page moves away from it, which would mean the title list is stale."""
    rows = []
    for team_abbr in teams.ALL_TEAMS:
        current_title = teams.full_name(team_abbr)
        answer = download.wikipedia_api({"action": "query", "titles": current_title, "redirects": "1"})
        page = answer["query"]["pages"][0]
        was_redirect = bool(answer["query"].get("redirects"))
        moves_away = download.wikipedia_api({
            "action": "query", "list": "logevents", "letype": "move", "letitle": current_title,
        })["query"]["logevents"]
        former_titles = teams.FORMER_FULL_NAMES.get(team_abbr, [])
        moves_into_current = []
        for old_title in former_titles:
            log = download.wikipedia_api({
                "action": "query", "list": "logevents", "letype": "move", "letitle": old_title,
            })["query"]["logevents"]
            for event in log:
                moves_into_current.append(f"{old_title} -> {event['params']['target_title']} on {event['timestamp'][:10]}")
        rows.append({
            "team": team_abbr,
            "current_title": current_title,
            "article_exists": "missing" not in page,
            "current_title_is_redirect": was_redirect,
            "moves_away_logged": len(moves_away),
            "latest_move_away": max((event["timestamp"][:10] for event in moves_away), default=""),
            "former_titles_summed": "; ".join(former_titles),
            "move_log": "; ".join(moves_into_current),
        })
    return pd.DataFrame(rows)


def _page_summary(title):
    """Resolve redirects and report whether the page is a disambiguation page
    and whether its opening text talks about a quarterback."""
    answer = download.wikipedia_api({
        "action": "query", "titles": title, "redirects": "1",
        "prop": "pageprops|extracts", "exintro": "1", "explaintext": "1", "exchars": "600",
    })
    page = answer["query"]["pages"][0]
    if "missing" in page or "invalid" in page:
        return None
    opening_text = page.get("extract", "").lower()
    return {
        "resolved_title": page["title"],
        "is_disambiguation": "disambiguation" in page.get("pageprops", {}),
        "mentions_quarterback": "quarterback" in opening_text,
        "mentions_football": "football" in opening_text,
    }


def resolve_quarterback_title(player_name):
    """Find a quarterback's English Wikipedia article.

    Common names like "Josh Allen" lead to a disambiguation page, so the
    football-specific titles are tried first. Returns a dict that says how sure
    the match is; anything not 'sure' is written out for a human to review.
    """
    candidate_titles = [
        f"{player_name} (American football)",
        f"{player_name} (quarterback)",
        player_name,
    ]

    for title in candidate_titles:
        summary = _page_summary(title)
        if summary is None or summary["is_disambiguation"]:
            continue
        if summary["mentions_quarterback"]:
            return {"player_name": player_name, "tried_title": title,
                    "resolved_title": summary["resolved_title"], "confidence": "sure",
                    "note": "opening text mentions quarterback"}

    # Fall back to Wikipedia search and flag the result for review.
    search = download.wikipedia_api({
        "action": "query", "list": "search", "srsearch": f"{player_name} American football quarterback",
        "srlimit": "5",
    })
    for hit in search["query"]["search"]:
        if hit["title"].lower().startswith(player_name.lower()):
            summary = _page_summary(hit["title"])
            if summary and not summary["is_disambiguation"] and summary["mentions_football"]:
                return {"player_name": player_name, "tried_title": "search",
                        "resolved_title": summary["resolved_title"], "confidence": "unsure",
                        "note": "found by search; check it is the right player"}
    return {"player_name": player_name, "tried_title": "", "resolved_title": "",
            "confidence": "not_found", "note": "no article found"}
