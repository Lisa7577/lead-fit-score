"""Bonus : où le score n'est-il pas d'accord avec les règles actuelles ?

Lancer : python rapport.py     puis ouvrir docs/shadow_report.html

Ce rapport lit outcome et won_mrr_eur : c'est une analyse du passé, comme le backtest.
Le score, lui, ne voit toujours pas ces colonnes.
"""
from pathlib import Path

import pandas as pd

from backtest import SEUIL_CHOISI, noter_les_300
from score import scorer

SORTIE = Path(__file__).parent / "docs" / "shadow_report.html"

# Le MRR signé dépend surtout du nombre de contacts : on regroupe les leads par tranche.
LIMITES = [0, 2_000, 10_000, 50_000, float("inf")]
TRANCHES = ["under 2,000", "2,000 to 10,000", "10,000 to 50,000", "over 50,000"]

# Part des leads rappelés qui signeraient : trois scénarios, du prudent à l'optimiste.
SCENARIOS = [0.10, 0.25, 0.50]


def preparer():
    """Renvoie tous les leads notés, les rejetés à revoir et le MRR médian par tranche."""
    leads = noter_les_300("aucune")
    leads["rationale"] = [scorer(brut, "aucune")["rationale"] for brut in leads.to_dict("records")]
    leads["tranche"] = pd.cut(leads["contacts_in_account"], LIMITES, labels=TRANCHES).astype(object)

    won = leads[leads["outcome"] == "won"]
    mrr_median = won.groupby("tranche")["won_mrr_eur"].median().reindex(TRANCHES)

    a_revoir = leads[(leads["outcome"] == "disqualified") & (leads["score"] >= SEUIL_CHOISI)].copy()
    # Un client qui paie déjà ne rapporte que la différence, jamais moins de 0.
    gain = a_revoir["tranche"].map(mrr_median) - a_revoir["current_monthly_spend_eur"]
    a_revoir["potentiel"] = gain.clip(lower=0)
    # Le score dit qui nous ressemble, le potentiel dit qui rappeler en premier.
    a_revoir = a_revoir.sort_values(["potentiel", "score"], ascending=False, na_position="last")
    return leads, a_revoir, mrr_median


def tableau(lignes):
    return pd.DataFrame(lignes).to_html(index=False, border=0)  # pandas échappe le HTML


def ecrire(leads, a_revoir, mrr_median):
    haut = leads["score"] >= SEUIL_CHOISI
    rejete = leads["outcome"] == "disqualified"
    won = leads["outcome"] == "won"
    total = a_revoir["potentiel"].sum()

    accords = tableau([
        {"": "Opened as a deal by the current rules",
         f"Score {SEUIL_CHOISI} or more": f"{(~rejete & haut).sum()} deals, {(won & haut).sum()} won",
         f"Score under {SEUIL_CHOISI}": f"{(~rejete & ~haut).sum()} deals, {(won & ~haut).sum()} won"},
        {"": "Rejected by the current rules",
         f"Score {SEUIL_CHOISI} or more": f"{(rejete & haut).sum()} leads to look at again",
         f"Score under {SEUIL_CHOISI}": f"{(rejete & ~haut).sum()} leads, both agree"}])
    scenarios = tableau([
        {"If this share signs": f"{taux:.0%}", "New customers": round(taux * len(a_revoir)),
         "Extra MRR": f"€{taux * total:,.0f} per month"} for taux in SCENARIOS])
    potentiels = tableau([{"Contacts": tranche, "Median MRR of past customers": f"€{mrr:,.0f}"}
                          for tranche, mrr in mrr_median.items()])
    liste = tableau([
        {"Lead": lead["lead_id"], "Company": lead["company_name"], "Score": lead["score"],
         "Potential extra MRR": "unknown" if pd.isna(lead["potentiel"]) else f"€{lead['potentiel']:,.0f}",
         "Why the score likes it": lead["rationale"],
         "Before calling": "Enterprise team?" if lead["company_size"] == "1000+" else ""}
        for lead in a_revoir.to_dict("records")])

    SORTIE.write_text(f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Shadow report</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body {{ font: 16px/1.5 system-ui, sans-serif; color: #1b2b26; max-width: 1080px; margin: 40px auto; padding: 0 20px; }}
h1 {{ font-size: 30px; line-height: 1.2; margin-bottom: 8px; }}
h2 {{ font-size: 20px; margin-top: 40px; }}
p {{ max-width: 70ch; }}
.scroll {{ overflow-x: auto; }}
table {{ border-collapse: collapse; font-size: 14px; }}
th, td {{ text-align: left; vertical-align: top; padding: 8px 16px 8px 0; border-bottom: 1px solid #d9e2de; }}
th {{ color: #0b7a55; }}
td:first-child {{ white-space: nowrap; }}
</style></head><body>
<h1>{len(a_revoir)} rejected leads look like our customers</h1>
<p>Shadow report on the 300 past leads. It compares the fit score, at a threshold of {SEUIL_CHOISI},
with what the current routing rules decided.</p>

<h2>Where the score and the rules disagree</h2>
<div class="scroll">{accords}</div>
<p>The disagreement goes both ways: the score finds leads worth a second look, and deals that
took sales time with little chance of signing.</p>

<h2>What the rejected leads could be worth</h2>
<div class="scroll">{scenarios}</div>
<p>Deals with a similar score signed {(won & haut).sum() / (~rejete & haut).sum():.0%} of the time. Treat that
as a ceiling: these leads were rejected, perhaps for a reason that is not in the data.
{a_revoir["potentiel"].isna().sum()} leads with an unknown contact count are valued at zero.</p>

<h2>Who to call first</h2>
<p>The score says who resembles our customers. It does not say how much is at stake, and the number
of contacts does. For each lead, the potential extra MRR is the
median below minus what the company already pays. The list is sorted by it, then by score.</p>
<div class="scroll">{potentiels}</div>

<h2>Proposed test</h2>
<p>Give the first 20 leads to one sales rep for two weeks, and agree on the rule before starting:
for example, continue if at least 3 become real opportunities, stop otherwise. This tests the score
on leads the current rules never let through, which the backtest cannot do.</p>

<h2>The {len(a_revoir)} leads</h2>
<div class="scroll">{liste}</div>
</body></html>
""", "utf-8")


if __name__ == "__main__":
    leads, a_revoir, mrr_median = preparer()
    ecrire(leads, a_revoir, mrr_median)
    print(f"{len(a_revoir)} leads rejetés à revoir : ouvre docs/{SORTIE.name}")
