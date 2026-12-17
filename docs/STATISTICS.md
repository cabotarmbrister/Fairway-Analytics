# Statistics definitions

Every number in Fairway Analytics is computed from stored rounds by the functions in
`src/fairway_analytics/analytics/`. This page defines each one precisely.

## Ground rules

1. **Missing is not zero.** Putts, fairways, greens in regulation (GIR) and penalties are optional.
   A blank is stored as `NULL` and excluded from that statistic's denominator. It is never
   counted as 0.
2. **9-hole and 18-hole rounds are never averaged together on raw score.** Raw averages are
   reported per round type. When the two are compared or combined, the app uses an explicitly
   labelled **per-18-holes** normalisation (below).
3. **Pooled rates.** Percentages are total successes ÷ total opportunities across all holes in the
   selection, not an average of per-round percentages. A 9-hole round therefore carries half the
   weight of an 18-hole round.
4. **Minimum data.** Cards show "Not enough data" rather than a misleading number (for example,
   standard deviation needs at least 3 rounds and trends need 5 rounds spanning 14+ days).

Notation: for hole *h*, `strokes_h`, `par_h`, `putts_h`, etc. For a round *r*, `H_r` is its set of holes.

## Per-round values (`round_summary.summarize_rounds`)

| Value | Definition |
|---|---|
| Score | Σ strokes_h over H_r (strokes include penalty strokes) |
| Par | Σ par_h over H_r |
| To par | Score − Par |
| **To par per 18** | To par × 18 / \|H_r\|. A 9-hole round at +8 counts as +16 per 18. Always labelled "per 18 holes". |
| Putts (total) | Σ putts_h, **only if every hole recorded putts**; otherwise missing |
| Putts per 18 | (Σ recorded putts / number of holes with putts recorded) × 18 |
| Fairways hit / possible | hits / par-4 and par-5 holes with a recorded fairway result |
| GIR hit / tracked | GIR = yes / holes with GIR recorded |
| Penalties (total) | Σ penalty_strokes, **only if every hole recorded penalties** |
| Penalties per 18 | (Σ recorded penalties / holes with penalties recorded) × 18 |

## Headline statistics (`metrics.overview`)

| Statistic | Definition |
|---|---|
| Average score | Mean of Score, computed **separately** for 18-hole and 9-hole rounds |
| Average score relative to par | Mean of To par per round type; dashboard card shows the pooled **Σ To par / Σ holes × 18** |
| Best / worst round | Lowest / highest Score among 18-hole rounds (9-hole rounds if there are no 18s). Ties broken by To par, then date. |
| Best/worst list (Analytics) | Ranked by To par per 18, so 9- and 18-hole rounds compare fairly |
| Average putts per round | Mean Putts (total) over rounds with complete putting data, per round type |
| Putts per hole | Σ putts / holes with putts recorded |
| Putts per GIR | Mean putts on holes where GIR = yes and putts were recorded |
| Three-putt rate | Holes with putts ≥ 3 / holes with putts recorded |
| One-putt rate | Holes with putts ≤ 1 / holes with putts recorded |
| Fairways hit % | Σ fairways hit / Σ par-4 and par-5 holes with a recorded result. Par 3s are never eligible: a fairway value entered on a par 3 is dropped with a warning. |
| GIR % | Σ GIR = yes / Σ holes with GIR recorded. GIR means on the green in (par − 2) strokes or fewer. |
| Scrambling % | Holes scored at par or better / holes where GIR = no |
| Penalties per round | Mean Penalties (total) over rounds with complete penalty data, per round type |
| Penalties per 18 | Σ recorded penalties / holes with penalties recorded × 18 |
| Birdie % | Holes with strokes − par = −1 / all holes |
| Birdie-or-better % | strokes − par ≤ −1 |
| Par % | strokes − par = 0 |
| Bogey % | strokes − par = +1 |
| Double-bogey-or-worse % | strokes − par ≥ +2 |
| Std. deviation (18-hole) | Sample standard deviation (n − 1) of 18-hole Scores; needs ≥ 3 rounds |
| Std. deviation (per 18) | Sample standard deviation of To par per 18 across all rounds; needs ≥ 3 |
| Typical range | 25th–75th percentile of 18-hole Scores; needs ≥ 4 rounds |

## Breakdowns (`breakdowns.py`)

- **Scoring distribution**: share of holes that were eagle-or-better, birdie, par, bogey, double
  bogey, triple bogey or worse.
- **Performance by par type**: for par 3s, 4s and 5s, the number of holes, average strokes, average
  strokes over par, outcome shares, putts per hole and GIR %.
- **Performance by course**: rounds played, average 18-hole score (18-hole rounds only), best
  18-hole score, pooled To par per 18, fairways %, GIR %, putts per 18 and last played date.
- **Trouble holes**: (course, hole number) pairs played at least twice, ranked by mean strokes
  over par.

## Trends (`trends.py`)

- **Score trend chart**: raw Score when every round in the selection has the same hole count;
  otherwise To par per 18 (9-hole rounds drawn as hollow markers). The axis label says which.
- **Rolling N-round average**: mean of the last N rounds that recorded the value, in date order.
  Shown only once N values exist.
- **Rolling fairway/GIR %**: pooled, Σ hits / Σ opportunities over the last N rounds that tracked
  the stat.
- **Monthly average**: mean per calendar month, with the round count shown in the tooltip.
- **Improvement trend**: least-squares slope of To par per 18 against date, expressed per 30 days.
  Negative means improving. Needs ≥ 5 rounds spanning ≥ 14 days.
- **Consistency over time**: rolling sample standard deviation of To par per 18 over the last 10
  rounds (shown once 5 exist).
- **Recent vs earlier**: the last k = min(10, ⌊n/2⌋) rounds compared with all earlier rounds. Each
  metric uses the same pooled definitions as above. Changes smaller than a threshold (0.5 strokes,
  0.5 putts, 3 percentage points, 0.3 penalties) are reported as "about the same".

## Observations (`insights.py`)

Plain-language statements built only from the statistics above. There are no outside benchmarks.
Thresholds used: trend of at least ±0.3 strokes per 18 per month; three-putt rate ≥ 10% flagged
and ≤ 5% praised; penalties ≥ 1.5 per 18 flagged; "fairways lead to greens" shown when GIR after
a hit fairway beats GIR after a miss by 10+ points (5+ holes in each group).

## Not calculated

- **Handicap Index**: requires course rating, slope rating and the World Handicap System rules
  (score differentials, net double bogey, best 8 of 20…). Would need new course/tee data first.
- **Strokes gained**: requires shot-level distances and a baseline dataset.
