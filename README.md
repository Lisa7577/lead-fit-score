# Lead fit score

A score from 1 to 100 that says how closely an inbound lead resembles the companies that buy Brevo PRO, with a one-sentence explanation for the sales rep. It runs in shadow mode: scores are computed, stored and written on CRM deals, but they decide nothing yet.

```
POST /score  →  {"score": 70, "rationale": "Upgrade (already pays €49/month); For: work email, decision-maker (Head of CRM); To check: large company with very few contacts; Country: GB (not scored).", "score_version": "v1-rules"}
```

**Demo video** (under 3 minutes, in French): [docs/demo.mp4](docs/demo.mp4). GitHub cannot play it in the page: click **View raw** to download it.

## Results on the 300 past leads

| | |
|---|---|
| Separation of won and disqualified leads (AUC) | 0.90 |
| Won leads kept at the threshold of 60 | 56 out of 58, or 98% of signed MRR |
| Disqualified leads set aside at 60 | 72% |
| Win rate of past deals scored 60 or more | 50% (56 of 113) |
| Win rate of past deals scored under 60 | 9% (2 of 23) |

AUC is the probability that a won lead gets a better score than a disqualified one: 0.5 is chance, 1 is perfect. Method and limits: [docs/backtest.md](docs/backtest.md).

**Going further.** 46 leads rejected by the current rules score 60 or more. `rapport.py` turns them into a call list, sorted by what each one could be worth, and proposes a small test with one sales rep. See `docs/shadow_report.html` (download it and open it in a browser).

## Setup

Tested with Python 3.10 and 3.13.

```
python -m venv .venv
.venv\Scripts\activate            # Windows
source .venv/bin/activate         # macOS, Linux
pip install -r requirements.txt
```

The score, the API and the batch need no key. For the CRM sync:

1. Copy `.env.example` to `.env` and fill in `BREVO_API_KEY`. `.env` is excluded from the repository.
2. On a new Brevo account, open the deals page once and create the default pipeline. Without it, the API answered `500: no config details found`.

`GEMINI_API_KEY` is optional. It is only used to compare the rules with an LLM.

## Run

| Goal | Command |
|---|---|
| Score a file and store the results | `python batch.py "data/FDE use case - Data.xlsx"` |
| Start the API, then open http://127.0.0.1:8000/docs | `uvicorn api:app` |
| Run the backtest | `python backtest.py` |
| Create the deals in Brevo (try with 3 first) | `python crm.py creer 3`, then `python crm.py creer` |
| Write the scores on the deals | `python crm.py synchro` |
| Same, every 15 minutes | `python crm.py synchro 15` |
| List the rejected leads worth a second look | `python rapport.py`, then open `docs/shadow_report.html` |
| Compare rules, keywords and LLM | `python comparer.py` |

Run the batch before the CRM sync, because the sync reads the stored scores.

Tests use plain asserts and never call Brevo or Gemini: `python test_nettoyage.py`, and the same for `test_score.py`, `test_texte.py`, `test_service.py` and `test_crm.py`.

## How it works

| File | Role |
|---|---|
| `nettoyage.py` | Cleans a lead and flags missing or contradictory fields |
| `score.py` | Adds up the points and writes the explanation |
| `api.py`, `batch.py` | Two entry points to the same scoring function |
| `stockage.py` | Stores every score in SQLite, with its version, time and raw inputs |
| `crm.py` | Creates the deals and keeps their score up to date |
| `backtest.py`, `rapport.py` | Measure the score, and list where it disagrees with the current rules |
| `texte.py`, `comparer.py` | Read the free text with keywords or an LLM, and compare them |

**The scorecard.** Every lead starts at 40, and the total is kept between 1 and 100.

| Criterion | Points |
|---|---|
| Work email / free email | +15 / −20 |
| Decision-maker / other job title | +15 / −25 |
| 51-200 or 201-1000 employees | +15 |
| 1-10 or 11-50 employees | −5 |
| 1000+ employees | 0 |
| 50,000+ contacts / 10,000 to 50,000 | +10 / +5 |

To change a weight, edit the constants at the top of `score.py`, change `SCORE_VERSIONS` and run the backtest again.

## Choices

- **The grey columns cannot reach the score.** Cleaning only copies a list of allowed fields, and tests check it.
- **A missing field is worth 0 points and is named in the explanation.** Empty means "not measured", so a penalty would punish a lead for our own gap.
- **Contradictions are flagged, not corrected.** A shop with 5 employees can really have 200,000 contacts, so the sales rep decides.
- **Country is shown but not scored.** There are only 18 leads from India and 10 from Nigeria, too few to penalise a country.
- **An existing paying customer gets an "Upgrade" label and no points.** Payers and non-payers sign at the same rate here (19%).
- **The sync polls Brevo.** It works without a public address and catches up by itself after an outage. A delay has no effect in shadow mode.
- **Running the sync twice changes nothing.** It first reads the deals in Brevo, linked by a "Lead ID" field, then writes only what is missing or different.
- **If the database fails, the API still answers.** The error is logged and the batch can score the lead again. Blocking the routing would cost more.

## Assumptions

1. "Disqualified" means rejected by the current rules, not proven to be a bad lead.
2. Some companies with 1000+ employees go to the Enterprise team, which would explain their low win rate (15%).
3. For an upgrade, `won_mrr_eur` is the new monthly total, not the increase.

## Limits

- The weights were chosen after looking at the same 300 leads, so new leads will probably score less well. Shadow mode is the real test.
- All won leads had already passed the current rules, so the backtest cannot prove that the score finds new customers.
- There is no authentication on the API, because it runs locally.

## How I used AI

I worked with Claude as a pair programmer. It read the case and the data, proposed options with their pros and cons, and wrote the code and the tests. I made the scoring, metric, threshold, LLM and sync decisions, and ran everything on my machine and my own Brevo account.

Gemini (`gemini-3.5-flash-lite`, free tier) was used for the LLM comparison only: [docs/llm-vs-rules.md](docs/llm-vs-rules.md). For production, see [docs/architecture.md](docs/architecture.md).
