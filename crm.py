"""Synchronisation avec le CRM Brevo. La clé BREVO_API_KEY doit être dans .env.

python crm.py creer 3      crée les 3 premiers deals (pour essayer)
python crm.py creer        crée tous les deals manquants
python crm.py synchro      écrit les scores manquants ou périmés
python crm.py synchro 15   fait pareil toutes les 15 minutes (polling)

Relancer une commande ne crée jamais de doublon : on lit d'abord ce qui existe chez
Brevo, puis on n'écrit que ce qui manque. Après un arrêt, il suffit donc de relancer.
"""
import os
import sys
import time
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

import stockage

DOSSIER = Path(__file__).parent
FICHIER = DOSSIER / "data" / "FDE use case - Data.xlsx"
load_dotenv(DOSSIER / ".env", encoding="utf-8-sig")

URL = "https://api.brevo.com/v3/crm"
DEALS_PAR_PAGE = 50

# Nos champs de deal : libellé affiché dans Brevo -> type.
# "Lead ID" fait le lien entre le deal du CRM et notre lead.
CHAMPS = {"Lead ID": "text", "Fit score": "number",
          "Fit score version": "text", "Fit score rationale": "text"}

# Mot à chercher dans le nom de l'étape (« Won », « Gagné », « Affaire gagnée »...).
ETAPES = {"won": ("won", "gagn"), "lost": ("lost", "perdu")}


def appeler(methode, chemin, **options):
    """Appelle l'API Brevo et renvoie sa réponse. Lève une erreur en cas d'échec."""
    reponse = requests.request(methode, URL + chemin, timeout=20,
                               headers={"api-key": os.environ["BREVO_API_KEY"]}, **options)
    if not reponse.ok:
        raise requests.HTTPError(f"Brevo a répondu {reponse.status_code} : {reponse.text[:200]}")
    return reponse.json() if reponse.content else None


def lire_champs():
    """Lit les champs de deal qui existent chez Brevo. Renvoie libellé -> nom interne."""
    return {champ["label"]: champ["internalName"] for champ in appeler("GET", "/attributes/deals")}


def preparer_champs():
    """Crée nos champs s'ils n'existent pas, puis renvoie libellé -> nom interne."""
    existants = lire_champs()
    for libelle, type_du_champ in CHAMPS.items():
        if libelle not in existants:
            appeler("POST", "/attributes", json={"objectType": "deals", "label": libelle,
                                                 "attributeType": type_du_champ})
    return lire_champs()


def lire_deals(champ_lead_id):
    """Lit tous les deals, page par page. Renvoie lead_id -> deal."""
    deals, debut = {}, 0
    while True:
        page = appeler("GET", "/deals", params={"limit": DEALS_PAR_PAGE, "offset": debut,
                                                "sort": "asc"}).get("items") or []
        if not page:
            return deals
        for deal in page:
            lead_id = deal["attributes"].get(champ_lead_id)
            if lead_id:  # un deal sans lead_id n'est pas à nous : on n'y touche pas
                deals[lead_id] = deal
        debut += len(page)


def trouver_etapes():
    """Renvoie l'id du pipeline et les ids des étapes won et lost."""
    vues = []
    for pipeline in appeler("GET", "/pipeline/details/all"):
        etapes = {}
        for etape in pipeline["stages"]:
            nom = etape["name"].lower()
            vues.append(etape["name"])
            for resultat, (mot_anglais, mot_francais) in ETAPES.items():
                if mot_anglais in nom or mot_francais in nom:
                    etapes[resultat] = etape["id"]
        if len(etapes) == 2:
            return pipeline["pipeline"], etapes
    sys.exit(f"Étapes « gagné » et « perdu » introuvables. Étapes vues : {vues}. "
             "Ajoute leurs noms dans ETAPES, en haut de crm.py.")


def creer_deals(maximum=None):
    """Crée les deals manquants pour les leads qui ont un deal_id. Renvoie leur nombre.
    Ici, lire outcome est permis : c'est l'historique des ventes, pas le score."""
    # Le pipeline d'abord : sur un compte neuf, cet appel crée le pipeline par défaut.
    pipeline, etapes = trouver_etapes()
    champs = preparer_champs()
    existants = lire_deals(champs["Lead ID"])
    leads = pd.read_excel(FICHIER)
    leads = leads[leads["deal_id"].notna() & ~leads["lead_id"].isin(existants)].head(maximum)
    for lead in leads.to_dict("records"):
        appeler("POST", "/deals", json={
            "name": f"{lead['company_name']} ({lead['lead_id']})",
            "attributes": {"pipeline": pipeline, "deal_stage": etapes[lead["outcome"]],
                           champs["Lead ID"]: lead["lead_id"]},
        })
    print(f"{len(leads)} deal(s) créé(s), {len(existants)} existai(en)t déjà.")
    return len(leads)


def synchroniser():
    """Écrit le dernier score sur chaque deal, sauf s'il y est déjà. Renvoie le nombre d'écritures."""
    champs = preparer_champs()
    ecrits, sans_score = 0, 0
    for lead_id, deal in lire_deals(champs["Lead ID"]).items():
        score = stockage.dernier_score(lead_id, stockage.BASE)
        if score is None:
            sans_score += 1
            continue
        voulu = {champs["Fit score"]: score["score"],
                 champs["Fit score version"]: score["score_version"],
                 champs["Fit score rationale"]: score["rationale"]}
        actuel = {champ: deal["attributes"].get(champ) for champ in voulu}
        if actuel != voulu:
            appeler("PATCH", f"/deals/{deal['id']}", json={"attributes": voulu})
            ecrits += 1
    print(f"{ecrits} score(s) écrit(s), {sans_score} deal(s) sans score.")
    return ecrits


def main(commande="", nombre=None):
    if not os.environ.get("BREVO_API_KEY"):
        sys.exit("Ajoute BREVO_API_KEY dans le fichier .env.")
    nombre = int(nombre) if nombre else None
    if commande not in ("creer", "synchro"):
        sys.exit(__doc__)
    while True:
        try:
            if commande == "creer":
                creer_deals(nombre)
            else:
                synchroniser()
        except requests.RequestException as erreur:
            print(f"\nArrêt : {erreur}\nRien n'est perdu, une relance reprendra au même endroit.")
        if commande == "creer" or nombre is None:
            return
        time.sleep(nombre * 60)


if __name__ == "__main__":
    main(*sys.argv[1:])
