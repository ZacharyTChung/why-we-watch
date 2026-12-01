# M4: do the attention proxies track TV audiences?

2025 season, 68 national-window games with like-for-like TV audiences (data/reference/tv_audiences.csv, collected by Claude). Spearman rank correlation with TV viewers, 95% bootstrap intervals (4,000 resamples of games). The last column is the paired difference from raw views; "within noise" means its 95% interval includes zero.

## As measured

| Proxy | rho [95% CI] | Minus raw views [95% CI] |
|---|---|---|
| Wikipedia raw views (two-day) | 0.48 [0.25, 0.67] | reference |
| Wikipedia excess views (two-day) | 0.45 [0.22, 0.65] | -0.03 [-0.11, +0.04] within noise |
| Wikipedia lift (two-day) | 0.37 [0.11, 0.58] | -0.12 [-0.34, +0.10] within noise |
| Wikipedia lift (one-day) | 0.30 [0.02, 0.54] | -0.19 [-0.42, +0.04] within noise |

## After removing the slot average (how the models compare games)

| Proxy | rho [95% CI] | Minus raw views [95% CI] |
|---|---|---|
| Wikipedia raw views (two-day) | 0.40 [0.16, 0.65] | reference |
| Wikipedia excess views (two-day) | 0.37 [0.11, 0.61] | -0.04 [-0.12, +0.03] within noise |
| Wikipedia lift (two-day) | 0.24 [-0.05, 0.48] | -0.19 [-0.43, +0.04] within noise |
| Wikipedia lift (one-day) | 0.17 [-0.14, 0.46] | -0.25 [-0.54, +0.01] within noise |

Not available yet: YouTube highlight views (no YouTube API key).

## Main Wikipedia outcome

Rule (set by Zach): excess views is the main Wikipedia outcome unless it tracks TV clearly worse than raw views (the 95% interval of the difference entirely below zero, plain or slot-adjusted).

Result: excess clearly worse than raw = **False**, so the main Wikipedia outcome is **wiki_excess**. Two-day lift stays as the "surge" outcome for drama and stakes.
