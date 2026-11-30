"""M1: download everything and write results/m1_audit.md.

The YouTube half only runs when YOUTUBE_API_KEY is set. Without it, the audit
says so plainly and the go/no-go highlight check is marked as not run.
"""

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from why_we_watch import download, match_videos, paths, wikipedia, youtube

CHART_TEAMS = ["KC", "DAL", "JAX"]  # a national brand, the biggest brand, a small market
CHART_SEASON = 2024
COVERAGE_TARGET = 0.90
MIN_VIDEO_AGE_DAYS_FOR_2026 = 2


def load_regular_season_games():
    all_games = pd.read_csv(paths.NFLVERSE_DIR / "games.csv")
    is_ours = (all_games["season"].isin(paths.SEASONS)) & (all_games["game_type"] == "REG")
    games = all_games[is_ours].copy()
    games["kickoff_utc"] = match_videos.kickoff_times_utc(games)
    return games


def find_lasting_drops(team_views):
    """A lasting fall in a team's daily views can mean its article was renamed
    and we are missing the new title. Views always fall after the season (and
    after a playoff run), so only flag a drop that lasts: the median of the next
    180 days below 20% of the median of the 365 days before."""
    warnings = []
    for team_abbr in team_views.columns:
        daily = team_views[team_abbr]
        checkpoints = pd.date_range(daily.index.min() + pd.Timedelta(days=365),
                                    daily.index.max() - pd.Timedelta(days=180), freq="28D")
        for checkpoint in checkpoints:
            before = daily[checkpoint - pd.Timedelta(days=365): checkpoint].median()
            after = daily[checkpoint: checkpoint + pd.Timedelta(days=180)].median()
            if before > 0 and after / before < 0.2:
                warnings.append(f"{team_abbr}: views after {checkpoint.date()} are {after / before:.0%} of the year before")
                break
    return warnings


def pageview_chart(team_views, games, save_path):
    season_games = games[games["season"] == CHART_SEASON]
    start = pd.Timestamp(season_games["gameday"].min()) - pd.Timedelta(days=21)
    end = pd.Timestamp(season_games["gameday"].max()) + pd.Timedelta(days=7)
    figure, axes = plt.subplots(len(CHART_TEAMS), 1, figsize=(10, 7), sharex=True)
    for axis, team_abbr in zip(axes, CHART_TEAMS):
        views = team_views.loc[start:end, team_abbr]
        axis.plot(views.index, views.values, color="#1f4e79", linewidth=1)
        team_game_days = season_games[(season_games["home_team"] == team_abbr) | (season_games["away_team"] == team_abbr)]
        for game_day in pd.to_datetime(team_game_days["gameday"]):
            axis.axvline(game_day, color="#c0504d", alpha=0.35, linewidth=1)
        axis.set_ylabel(f"{team_abbr}\nviews/day")
        axis.set_yscale("log")
    axes[0].set_title(f"English Wikipedia daily views, {CHART_SEASON} season (red lines = game days)")
    figure.tight_layout()
    figure.savefig(save_path, dpi=120)
    plt.close(figure)


def youtube_section(games):
    """Returns (markdown lines, per-season coverage dict or None)."""
    if not youtube.has_api_key():
        return [
            "## Highlight videos (YouTube)",
            "",
            "**Not run: YOUTUBE_API_KEY is missing from .env.** The fetching code "
            "(`src/why_we_watch/youtube.py`) and the title matcher "
            "(`src/why_we_watch/match_videos.py`, tested on real title formats) are ready. "
            "Once the key is added, rerun `python scripts/m1_audit.py` to fill in: how far back "
            "the uploads list reaches, fallbacks used, coverage per season, view count "
            "distribution and upload delay.",
            "",
            "Go/no-go check (>= 90% coverage every season): **not run yet**. Until it runs, the "
            "project uses Wikipedia lift as its main outcome (CLAUDE.md section 6).",
            "",
        ], None

    all_uploads, highlight_candidates = youtube.collect_highlight_candidates()
    statistics = youtube.fetch_statistics(list(highlight_candidates["video_id"]), "highlight_stats")
    candidates = highlight_candidates.merge(statistics, on="video_id", how="left")
    matched, unmatched = match_videos.match_all_videos(candidates, games)
    unmatched.to_csv(paths.YOUTUBE_DIR / "unmatched_videos.csv", index=False)
    oldest_upload = pd.to_datetime(all_uploads["published_at"]).min()

    freeze = pd.Timestamp(paths.DATA_FREEZE_DATE, tz="UTC")
    coverage = {}
    lines = ["## Highlight videos (YouTube)", "",
             f"Uploads list: {len(all_uploads):,} videos, oldest upload {oldest_upload.date()}.", ""]
    for season in paths.SEASONS:
        season_games = games[games["season"] == season]
        if season == paths.CURRENT_SEASON:
            old_enough = season_games["kickoff_utc"] <= freeze - pd.Timedelta(days=MIN_VIDEO_AGE_DAYS_FOR_2026)
            season_games = season_games[old_enough]
        season_matches = matched[matched["game_id"].isin(season_games["game_id"])]
        exactly_one = (season_matches["videos_for_this_game"] == 1).sum()
        coverage[season] = exactly_one / len(season_games)
    lines.append("| Season | Games counted | Share with exactly one matched video |")
    lines.append("|---|---|---|")
    for season, share in coverage.items():
        lines.append(f"| {season} | | {share:.1%} |")
    return lines, coverage


def main():
    download.download_nflverse()
    games = load_regular_season_games()

    title_checks = wikipedia.check_team_titles()
    team_views = wikipedia.team_daily_views()
    team_views.to_parquet(paths.PROCESSED_DIR / "team_daily_views.parquet")
    drop_warnings = find_lasting_drops(team_views)
    chart_path = paths.RESULTS_DIR / "m1_pageviews_chart.png"
    pageview_chart(team_views, games, chart_path)

    youtube_lines, coverage = youtube_section(games)

    games_per_season = games.groupby("season")["game_id"].count()
    completed_per_season = games[games["result"].notna()].groupby("season")["game_id"].count()
    season_total_views = team_views.groupby(team_views.index.year).sum().sum(axis=1)

    lines = ["# M1 data audit", "", f"Data frozen on {paths.DATA_FREEZE_DATE}. Written by `scripts/m1_audit.py`.", ""]
    lines += ["## Games (nflverse)", "", "| Season | Regular season games | Completed |", "|---|---|---|"]
    for season in paths.SEASONS:
        lines.append(f"| {season} | {games_per_season[season]} | {completed_per_season.get(season, 0)} |")
    lines += ["", "2022 has 271 games because the Bills vs Bengals game was canceled. "
              "`gametime` is US Eastern time (London games are listed at 09:30).", ""]
    lines += youtube_lines
    lines += ["## Wikipedia team pageviews", "",
              f"Daily English Wikipedia user views for all 32 team articles, {download.PAGEVIEWS_START} to {download.PAGEVIEWS_END}.",
              "", "Title check (current title must be a real article, not a redirect; former titles are summed):", "",
              title_checks.to_markdown(index=False) if hasattr(title_checks, "to_markdown") else title_checks.to_string(), ""]
    has_moves = title_checks[title_checks["moves_away_logged"] > 0]
    moved_teams = has_moves["team"].tolist()
    recent_moves = has_moves[has_moves["latest_move_away"] >= download.PAGEVIEWS_START[:4] + "-01-01"]
    lines += [f"Teams whose current title was ever moved away in the log: {', '.join(moved_teams) or 'none'}. "
              f"Latest such move: {has_moves['latest_move_away'].max() or 'n/a'}. "
              f"Moves inside the study window: {len(recent_moves)}. Every current title is a live article "
              "(not a redirect), so older moves were reverted and need no extra titles.", ""]
    lines += ["Lasting drops in views (possible missed renames): "
              + ("none" if not drop_warnings else ""), ""]
    for warning in drop_warnings:
        lines.append(f"- {warning}")
    lines += ["", "Total team-article views by calendar year:", ""]
    for year, total in season_total_views.items():
        lines.append(f"- {year}: {total:,.0f}")
    lines += ["", f"![pageviews chart](m1_pageviews_chart.png)", ""]

    (paths.RESULTS_DIR / "m1_audit.md").write_text("\n".join(lines))
    summary = {"youtube_available": coverage is not None, "coverage_by_season": coverage,
               "pageview_drop_warnings": drop_warnings, "moved_title_flags": moved_teams}
    (paths.RESULTS_DIR / "m1_summary.json").write_text(json.dumps(summary, indent=2, default=str))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
