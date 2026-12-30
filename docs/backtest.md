# Backtest on the 300 past leads

Reproduce with `python backtest.py`.

## Metric

- **AUC**, to judge the ranking. It is the probability that a won lead scores higher than a disqualified one. It does not depend on a threshold, so it compares two versions of the score fairly.
- **Won leads kept at the threshold**, to talk about business.

I did not use accuracy: always answering "disqualified" would already be right 74% of the time on won and disqualified leads.

| Comparison | AUC |
|---|---|
| Won and disqualified | 0.90 |
| Won and lost | 0.71 |

Median scores: won 85, lost 65, disqualified 35. Won and lost leads are harder to separate, which is expected: both were good enough to get a deal, and a loss also depends on price, timing or a competitor, which a fit score does not see.

## Threshold: 60

| Threshold | Won kept | Signed MRR kept | Disqualified set aside | Leads to handle |
|---|---|---|---|---|
| **60** | **56 of 58** | **98%** | **72%** | **159** |
| 65 | 55 of 58 | 89% | 73% | 155 |
| 70 | 46 of 58 | 83% | 80% | 117 |
| 75 | 36 of 58 | 75% | 91% | 78 |

Missing a customer costs more than one call too many. Going from 60 to 70 saves 42 leads but loses 10 customers out of 58. The threshold is only used to judge the score: in shadow mode it routes nothing.

## What it means for the sales team

- **Time saved:** 23 past deals score under 60, and only 2 of them were won.
- **Leads to look at again:** 46 disqualified leads score 60 or more. 12 of them already pay for a self-serve plan, and 17 describe a concrete project.

## Limits

- **The label is biased.** "Disqualified" is a decision of the current rules. A score that separates won and disqualified leads well may partly copy those rules, which is why won and lost is measured too.
- **The result is optimistic.** The weights were chosen after looking at these leads. As a check, a logistic regression on the same fields, tested on leads it had not seen, reached 0.86.
- **The sample is small.** With 58 won leads, one or two customers move the figures.
