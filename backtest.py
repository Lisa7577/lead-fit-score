"""Backtest : le score sépare-t-il les won des disqualified ?

Lancer : python backtest.py            (méthode choisie dans score.py)
     ou : python backtest.py mots_cles  (aucune, mots_cles ou llm)

Les analyses lisent la colonne "outcome". Le score, lui, ne la reçoit jamais.
"""
import sys
from pathlib import Path

import pandas as pd

from score import METHODE_TEXTE, SCORE_VERSIONS, scorer

FICHIER = Path(__file__).parent / "data" / "FDE use case - Data.xlsx"

# Seuil choisi : rater un client coûte plus cher qu'un appel de trop.
# Il sert à juger le score. En shadow mode, il ne décide de rien.
SEUIL_CHOISI = 60
SEUILS = [40, 50, 55, 60, 65, 70, 75, 80]


def auc(scores_won, scores_autres):
    """Probabilité qu'un won pris au hasard ait un meilleur score qu'un autre lead.
    On compare toutes les paires ; une égalité compte pour une demi-victoire."""
    victoires = 0
    for won in scores_won:
        victoires += (scores_autres < won).sum() + 0.5 * (scores_autres == won).sum()
    return victoires / (len(scores_won) * len(scores_autres))


def noter_les_300(methode):
    """Charge les leads et ajoute les colonnes score et score_version."""
    leads = pd.read_excel(FICHIER, sheet_name="leads")
    resultats = [scorer(brut, methode, en_batch=True) for brut in leads.to_dict("records")]
    leads["score"] = [resultat["score"] for resultat in resultats]
    leads["score_version"] = [resultat["score_version"] for resultat in resultats]
    return leads


def resumer(leads, seuil=SEUIL_CHOISI):
    """Calcule les métriques du backtest pour un seuil."""
    won = leads.loc[leads["outcome"] == "won", "score"]
    lost = leads.loc[leads["outcome"] == "lost", "score"]
    disqualified = leads.loc[leads["outcome"] == "disqualified", "score"]
    mrr_garde = leads.loc[leads["score"] >= seuil, "won_mrr_eur"].sum()
    return {
        "seuil": seuil,
        "AUC won/disq.": round(auc(won, disqualified), 2),
        "AUC won/lost": round(auc(won, lost), 2),
        "won gardés": f"{(won >= seuil).sum()}/{len(won)}",
        "MRR gardé %": round(100 * mrr_garde / leads["won_mrr_eur"].sum()),
        "disq. écartés %": round(100 * (disqualified < seuil).mean()),
        "lost écartés %": round(100 * (lost < seuil).mean()),
        "leads à traiter": (leads["score"] >= seuil).sum(),
    }


if __name__ == "__main__":
    methode = sys.argv[1] if len(sys.argv) > 1 else METHODE_TEXTE
    if methode not in SCORE_VERSIONS:
        sys.exit(f"Méthode inconnue. Choix possibles : {', '.join(SCORE_VERSIONS)}")
    leads = noter_les_300(methode)
    print("Versions du score :", leads["score_version"].value_counts().to_dict())
    print("Scores médians :", leads.groupby("outcome")["score"].median().to_dict())
    print(f"Seuil choisi : {SEUIL_CHOISI}\n")
    print(pd.DataFrame([resumer(leads, seuil) for seuil in SEUILS]).to_string(index=False))
