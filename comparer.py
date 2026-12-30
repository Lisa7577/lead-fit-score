"""Le LLM apporte-t-il quelque chose par rapport à des mots-clés ?

Lancer : python comparer.py     (la clé GEMINI_API_KEY doit être dans .env)
Durée : environ 3 minutes la première fois, car l'offre gratuite limite le nombre d'appels par minute.
"""
from pathlib import Path

import pandas as pd

from backtest import noter_les_300, resumer
from texte import DELAI_API, classer_par_llm, classer_par_mots_cles, durees

DIFFICILES = Path(__file__).parent / "data" / "textes_difficiles.csv"

methodes = ["aucune", "mots_cles", "llm"]
if classer_par_llm("Can you send me a quote?", en_batch=True) is None:
    print("Gemini n'est pas disponible : comparaison sans LLM.\n")
    methodes.remove("llm")

print("=== Test 1 : les 300 leads ===")
lignes = []
for methode in methodes:
    leads = noter_les_300(methode)
    lignes.append({"méthode": methode, **resumer(leads)})
    print(methode, ":", leads["score_version"].value_counts().to_dict())
print(pd.DataFrame(lignes).to_string(index=False))

print("\n=== Test 2 : messages difficiles ===")
difficiles = pd.read_csv(DIFFICILES)
difficiles["mots_cles"] = difficiles["texte"].map(classer_par_mots_cles)
if "llm" in methodes:
    difficiles["llm"] = [classer_par_llm(message, en_batch=True) for message in difficiles["texte"]]
for methode in methodes[1:]:
    justes = (difficiles[methode] == difficiles["categorie"]).sum()
    print(f"{methode} : {justes} bonnes catégories sur {len(difficiles)}")
if "llm" in methodes:
    erreurs = difficiles[difficiles["llm"] != difficiles["categorie"]]
    print("Erreurs du LLM :", erreurs[["texte", "categorie", "llm"]].to_dict("records"))
    print(f"{len(durees)} appel(s) à Gemini, les autres réponses viennent du fichier.")
    if durees:
        trop_lents = sum(duree > DELAI_API[1] for duree in durees)
        print(f"Temps médian {pd.Series(durees).median():.2f} s, {trop_lents} au-dessus de "
              f"{DELAI_API[1]} s (l'API passerait aux mots-clés)")
