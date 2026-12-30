# Architecture in production

```mermaid
flowchart LR
    F[Demo form] --> R[Lead routing]
    R -->|POST /score| S[Scoring service]
    S -->|score, rationale, version| R
    R -->|current rules still decide| A[Sales rep]
    S --> D[(Score store)]
    A -->|opens a deal| C[Brevo CRM]
    C -->|webhook: deal created| Y[Sync worker]
    Y -->|every 15 min: catch up| C
    D --> Y
    Y -->|score on the deal| C
    D --> M[Shadow report]
    C -->|won or lost| M
```

**What changes from the local version**

| Piece | Local | Production |
|---|---|---|
| Scoring service | One process | Two or more containers behind HTTPS, with an API key |
| Score store | SQLite file | PostgreSQL, because several containers write at once |
| CRM sync | Polling | Webhook for speed, polling as a safety net |
| Keys | `.env` file | Secret manager |

**When something breaks**

| Failure | What happens |
|---|---|
| Scoring service down or slow | Routing stops waiting after 2 s and continues with the current rules. The lead is scored later by the batch |
| Store down | The service still answers and logs the error. The batch scores the lead again |
| Brevo API down or limiting calls | The sync stops and the next run writes what is missing |
| Webhook lost | The next polling run finds the deal without a score |

**What to monitor:** response time, error rate, number of leads without a score, share of missing fields and score distribution. A sudden change in the last two often means the form changed, not the leads.

**Leaving shadow mode, in three steps**

1. **Observe.** For 4 to 8 weeks, compare the score with the current rules. Sales reps review a sample of the leads on which they disagree.
2. **Assist.** Show the score and its explanation to reps, and use it to order their list.
3. **Decide.** Let the score route part of the leads, compare the win rate with the rest, then extend.

Going back is one setting: the current rules stay in place. Each stored score keeps its version, so two versions can run side by side on the same leads.

**Personal data.** The free text can contain names or emails. Stored inputs need a retention period and restricted access. If an LLM is used, only the message is sent, under a paid contract that suits real leads.
