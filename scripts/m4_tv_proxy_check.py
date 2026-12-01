"""M4: do the attention proxies track real TV audiences?

TV audiences come from data/reference/tv_audiences.csv (2025 season only:
Nielsen changed its method for 2025, so seasons are never mixed).

For each proxy we report the Spearman rank correlation with TV viewers:
1. plain, and
2. after removing the slot average from both TV and the proxy, because the
   models compare games with slot already controlled.
Each comes with a 95% bootstrap interval (resampling games), plus the paired
difference from raw views, to say whether gaps between proxies are bigger
than the noise you get with about 70 games.

The script also applies the outcome rule Zach set on 2026-11-30: excess views
is the main Wikipedia outcome unless it tracks TV clearly worse than raw views,
meaning the 95% interval for (excess minus raw) is entirely below zero in the
plain or the slot-adjusted comparison.
"""

import json

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from why_we_watch import paths

MINIMUM_GAMES = 40
BOOTSTRAP_REPETITIONS = 4000
RANDOM_SEED = 2025
REFERENCE_PROXY = "wiki_views_total"

PROXIES = {
    "log_highlight_views": "YouTube highlight views",
    "wiki_views_total": "Wikipedia raw views (two-day)",
    "wiki_excess": "Wikipedia excess views (two-day)",
    "wiki_lift": "Wikipedia lift (two-day)",
    "wiki_lift_one_day": "Wikipedia lift (one-day)",
}


def remove_slot_average(values, slots):
    """Subtract each slot's mean, so only differences between games in the same slot remain."""
    frame = pd.DataFrame({"value": values, "slot": slots})
    return (frame["value"] - frame.groupby("slot")["value"].transform("mean")).to_numpy()


def correlations(sample, proxy_columns):
    """Spearman of TV with each proxy, plain and slot-adjusted, for one sample of games."""
    log_tv = np.log(sample["viewers_millions"].to_numpy())
    tv_without_slot = remove_slot_average(log_tv, sample["slot"].to_numpy())
    plain = {}
    slot_adjusted = {}
    for column in proxy_columns:
        proxy = sample[column].to_numpy(dtype=float)
        if column == "wiki_views_total":
            proxy = np.log(proxy)  # rank-neutral for the plain version; matters after removing slot means
        plain[column] = spearmanr(log_tv, proxy)[0]
        slot_adjusted[column] = spearmanr(tv_without_slot, remove_slot_average(proxy, sample["slot"].to_numpy()))[0]
    return plain, slot_adjusted


def interval(draws):
    return [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]


def bootstrap(games, proxy_columns):
    rng = np.random.default_rng(RANDOM_SEED)
    draws = {"plain": {column: [] for column in proxy_columns},
             "slot_adjusted": {column: [] for column in proxy_columns}}
    for _repetition in range(BOOTSTRAP_REPETITIONS):
        picked = rng.integers(0, len(games), len(games))
        plain, slot_adjusted = correlations(games.iloc[picked], proxy_columns)
        for column in proxy_columns:
            draws["plain"][column].append(plain[column])
            draws["slot_adjusted"][column].append(slot_adjusted[column])
    return {kind: {column: np.array(values) for column, values in by_column.items()}
            for kind, by_column in draws.items()}


def describe(estimate, draws, reference_draws):
    difference = draws - reference_draws
    difference_interval = interval(difference)
    return {
        "rho": float(estimate),
        "ci95": interval(draws),
        "difference_from_raw": float(np.median(difference)),
        "difference_ci95": difference_interval,
        "difference_within_noise": bool(difference_interval[0] <= 0 <= difference_interval[1]),
    }


def format_cell(result, is_reference):
    text = f"{result['rho']:.2f} [{result['ci95'][0]:.2f}, {result['ci95'][1]:.2f}]"
    if is_reference:
        return text, "reference"
    low, high = result["difference_ci95"]
    verdict = "within noise" if result["difference_within_noise"] else ("better" if low > 0 else "worse")
    return text, f"{result['difference_from_raw']:+.2f} [{low:+.2f}, {high:+.2f}] {verdict}"


def main():
    tv = pd.read_csv(paths.REFERENCE_DIR / "tv_audiences.csv", comment="#")
    if "like_for_like" not in tv.columns:
        tv["like_for_like"] = True
    games = pd.read_parquet(paths.PROCESSED_DIR / "games_table.parquet")
    merged = tv.merge(games, on="game_id", how="inner")
    usable = merged[merged["like_for_like"]].reset_index(drop=True)

    proxy_columns = [column for column in PROXIES if usable[column].notna().sum() >= MINIMUM_GAMES]
    summary = {"status": "pending", "games_entered": int(len(tv)), "games_like_for_like": int(len(usable)),
               "seasons": sorted(int(season) for season in usable["season"].unique()),
               "proxies_checked": proxy_columns,
               "proxies_not_available": [column for column in PROXIES if column not in proxy_columns]}
    lines = ["# M4: do the attention proxies track TV audiences?", ""]

    if len(usable) < MINIMUM_GAMES:
        lines += [f"**Pending.** {len(usable)} usable games; at least {MINIMUM_GAMES} are needed."]
    else:
        summary["status"] = "done"
        usable = usable.dropna(subset=proxy_columns).reset_index(drop=True)
        plain, slot_adjusted = correlations(usable, proxy_columns)
        draws = bootstrap(usable, proxy_columns)
        results = {"plain": {}, "slot_adjusted": {}}
        for kind, estimates in (("plain", plain), ("slot_adjusted", slot_adjusted)):
            for column in proxy_columns:
                results[kind][column] = describe(estimates[column], draws[kind][column],
                                                 draws[kind][REFERENCE_PROXY])
        summary["results"] = results
        summary["games_used"] = int(len(usable))

        lines += [
            f"2025 season, {len(usable)} national-window games with like-for-like TV audiences "
            f"(data/reference/tv_audiences.csv, collected by Claude). Spearman rank correlation with "
            f"TV viewers, 95% bootstrap intervals ({BOOTSTRAP_REPETITIONS:,} resamples of games). "
            "The last column is the paired difference from raw views; \"within noise\" means its "
            "95% interval includes zero.", ""]
        for kind, title in (("plain", "As measured"),
                            ("slot_adjusted", "After removing the slot average (how the models compare games)")):
            lines += [f"## {title}", "", "| Proxy | rho [95% CI] | Minus raw views [95% CI] |", "|---|---|---|"]
            for column in proxy_columns:
                rho_text, difference_text = format_cell(results[kind][column], column == REFERENCE_PROXY)
                lines.append(f"| {PROXIES[column]} | {rho_text} | {difference_text} |")
            lines.append("")
        if summary["proxies_not_available"]:
            lines += ["Not available yet: " + ", ".join(PROXIES[column] for column in summary["proxies_not_available"])
                      + " (no YouTube API key).", ""]

        # Zach's rule for the main Wikipedia outcome.
        excess_clearly_worse = any(results[kind]["wiki_excess"]["difference_ci95"][1] < 0
                                   for kind in ("plain", "slot_adjusted"))
        main_outcome = "wiki_log_views" if excess_clearly_worse else "wiki_excess"
        summary["main_wikipedia_outcome"] = main_outcome
        summary["excess_clearly_worse_than_raw"] = excess_clearly_worse
        lines += ["## Main Wikipedia outcome", "",
                  "Rule (set by Zach): excess views is the main Wikipedia outcome unless it tracks TV clearly "
                  "worse than raw views (the 95% interval of the difference entirely below zero, plain or "
                  "slot-adjusted).", "",
                  f"Result: excess clearly worse than raw = **{excess_clearly_worse}**, so the main Wikipedia "
                  f"outcome is **{main_outcome}**. Two-day lift stays as the \"surge\" outcome for drama and stakes.",
                  ""]

    (paths.RESULTS_DIR / "m4_proxy_check.md").write_text("\n".join(lines))
    (paths.RESULTS_DIR / "m4_summary.json").write_text(json.dumps(summary, indent=2))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
