"""Tests de la synchronisation, avec un faux Brevo en mémoire. Lancer : python test_crm.py"""
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import requests

import crm
import stockage
from batch import noter_fichier


class FauxBrevo:
    """Imite les routes de Brevo utilisées par crm.py."""
    def __init__(self):
        self.champs, self.deals, self.ecritures = {"Deal Name": "deal_name"}, [], 0
        self.etapes = [{"id": "N", "name": "New"}, {"id": "G", "name": "Won"}, {"id": "L", "name": "Lost"}]
        self.pipeline_cree = False  # un compte neuf n'a pas encore de pipeline
        self.limite = None  # nombre d'écritures acceptées avant l'erreur 429

    def request(self, methode, url, json=None, params=None, **_):
        chemin = url.removeprefix(crm.URL)
        reponse = requests.Response()
        reponse.status_code, resultat = 200, None
        if methode != "GET":
            if self.ecritures == self.limite:
                reponse.status_code = 429
                return reponse
            self.ecritures += 1
        if chemin == "/attributes/deals" and not self.pipeline_cree:
            reponse.status_code = 500  # réponse du vrai Brevo sur un compte neuf
        elif chemin == "/attributes/deals":
            resultat = [{"label": label, "internalName": nom} for label, nom in self.champs.items()]
        elif chemin == "/attributes":
            self.champs[json["label"]] = json["label"].lower().replace(" ", "_")
        elif chemin == "/pipeline/details/all":
            self.pipeline_cree = True
            resultat = [{"pipeline": "P", "stages": self.etapes}]
        elif methode == "GET":
            resultat = {"items": self.deals[params["offset"]:params["offset"] + params["limit"]]}
        elif methode == "POST":
            self.deals.append({"id": str(len(self.deals)), "attributes": dict(json["attributes"])})
        else:
            self.deals[int(chemin.split("/")[-1])]["attributes"].update(json["attributes"])
        if resultat is not None:
            reponse.json = lambda: resultat
            reponse._content = b"x"
        return reponse


def lancer(brevo, action):
    with patch("crm.requests.request", brevo.request), patch.dict(os.environ, BREVO_API_KEY="x"):
        return action()


def nouvelle_base():
    stockage.BASE = Path(tempfile.mkdtemp()) / "test.db"
    noter_fichier(crm.FICHIER, stockage.BASE)


def test_deux_lancements_sans_doublon():
    nouvelle_base()
    brevo = FauxBrevo()
    assert lancer(brevo, lambda: crm.creer_deals(3)) == 3
    assert lancer(brevo, crm.creer_deals) == 133
    assert lancer(brevo, crm.creer_deals) == 0
    assert len({deal["attributes"]["lead_id"] for deal in brevo.deals}) == len(brevo.deals) == 136
    assert lancer(brevo, crm.synchroniser) == 136
    assert lancer(brevo, crm.synchroniser) == 0


def test_bonne_etape_et_bon_score():
    nouvelle_base()
    brevo = FauxBrevo()
    lancer(brevo, crm.creer_deals)
    lancer(brevo, crm.synchroniser)
    leads = pd.read_excel(crm.FICHIER).set_index("lead_id")
    for deal in brevo.deals:
        champs = deal["attributes"]
        assert champs["deal_stage"] == {"won": "G", "lost": "L"}[leads.loc[champs["lead_id"], "outcome"]]
        assert champs["fit_score"] == stockage.dernier_score(champs["lead_id"], stockage.BASE)["score"]


def test_etapes_en_francais_ou_introuvables():
    brevo = FauxBrevo()
    brevo.etapes = [{"id": "E", "name": "En attente d'engagement"},
                    {"id": "G", "name": "Gagné"}, {"id": "L", "name": "Perdu"}]
    assert lancer(brevo, crm.trouver_etapes) == ("P", {"won": "G", "lost": "L"})
    brevo.etapes = [{"id": "X", "name": "Signature"}]
    try:
        lancer(brevo, crm.trouver_etapes)
        assert False, "le script aurait dû s'arrêter"
    except SystemExit as arret:
        assert "Signature" in str(arret)  # les étapes vues sont affichées


def test_reprise_apres_la_limite():
    nouvelle_base()
    brevo = FauxBrevo()
    brevo.limite = 50
    lancer(brevo, lambda: crm.main("creer"))  # s'arrête proprement
    assert len(brevo.deals) == 46  # 50 écritures, dont 4 créations de champs
    brevo.limite = None
    assert lancer(brevo, crm.creer_deals) == 90


def test_nouveau_score_reecrit_et_deal_etranger_ignore():
    nouvelle_base()
    brevo = FauxBrevo()
    lancer(brevo, lambda: crm.creer_deals(2))
    brevo.deals.append({"id": "2", "attributes": {"deal_name": "deal d'un collègue"}})
    lancer(brevo, crm.synchroniser)
    lead_id = brevo.deals[0]["attributes"]["lead_id"]
    nouveau = {"score": 12, "rationale": "x", "score_version": "v9"}
    stockage.enregistrer([({"lead_id": lead_id}, nouveau)], stockage.BASE)
    assert lancer(brevo, crm.synchroniser) == 1
    assert brevo.deals[0]["attributes"]["fit_score"] == 12
    assert brevo.deals[2]["attributes"] == {"deal_name": "deal d'un collègue"}


if __name__ == "__main__":
    for nom, test in list(globals().items()):
        if nom.startswith("test_"):
            test()
            print("OK", nom)
