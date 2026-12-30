"""Note tous les leads d'un fichier Excel ou CSV, avec le même code que l'API.

Lancer : python batch.py "data/FDE use case - Data.xlsx"
"""
import sys

import pandas as pd

from score import scorer
from stockage import BASE, enregistrer


def noter_fichier(chemin, base=BASE):
    """Note chaque lead du fichier, enregistre les scores et renvoie leur nombre."""
    if str(chemin).lower().endswith(".csv"):
        leads = pd.read_csv(chemin)
    else:
        leads = pd.read_excel(chemin)
    bruts = leads.to_dict("records")
    enregistrer([(brut, scorer(brut, en_batch=True)) for brut in bruts], base)
    return len(bruts)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit('Utilisation : python batch.py "chemin/du/fichier.xlsx"')
    print(f"{noter_fichier(sys.argv[1])} leads notés et enregistrés dans {BASE.name}")
