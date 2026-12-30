"""Tests de l'API, du batch et du stockage. Lancer : python test_service.py

Les tests écrivent dans une base temporaire, jamais dans scores.db.
"""
import json
import sqlite3
import tempfile
import time
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from fastapi.testclient import TestClient

import stockage
from api import app
from batch import noter_fichier

FICHIER = Path(__file__).parent / "data" / "FDE use case - Data.xlsx"
client = TestClient(app)


def nouvelle_base():
    """Branche l'API sur une base vide et renvoie son chemin."""
    stockage.BASE = Path(tempfile.mkdtemp()) / "test.db"
    return stockage.BASE


def compter(base):
    with closing(sqlite3.connect(base)) as connexion:
        return connexion.execute("SELECT COUNT(*) FROM scores").fetchone()[0]


def test_reponse_et_enregistrement():
    base = nouvelle_base()
    debut = time.perf_counter()
    reponse = client.post("/score", json={"lead_id": "L-1", "email_domain_type": "corporate"})
    assert time.perf_counter() - debut < 2
    assert reponse.status_code == 200
    assert set(reponse.json()) == {"score", "rationale", "score_version"}
    ligne = stockage.dernier_score("L-1", base)
    assert ligne["score"] == reponse.json()["score"] == 55
    assert ligne["scored_at"].endswith("+00:00")


def test_lead_mal_rempli_recoit_un_score():
    nouvelle_base()
    lead = {"lead_id": "L-1", "company_size": 12, "contacts_in_account": "beaucoup", "job_title": ""}
    assert client.post("/score", json=lead).json()["score"] == 40


def test_lead_id_obligatoire():
    nouvelle_base()
    assert client.post("/score", json={"country": "FR"}).status_code == 422


def test_colonnes_grises_jamais_stockees():
    base = nouvelle_base()
    client.post("/score", json={"lead_id": "L-1", "outcome": "won", "deal_id": "D-1"})
    entrees = json.loads(stockage.dernier_score("L-1", base)["inputs"])
    assert "outcome" not in entrees and "deal_id" not in entrees


def test_entrees_stockees_brutes():
    base = nouvelle_base()
    client.post("/score", json={"lead_id": "L-1", "job_title": " CMO "})
    assert json.loads(stockage.dernier_score("L-1", base)["inputs"])["job_title"] == " CMO "


def test_deux_appels_gardent_l_historique():
    base = nouvelle_base()
    client.post("/score", json={"lead_id": "L-1"})
    client.post("/score", json={"lead_id": "L-1", "email_domain_type": "corporate"})
    assert compter(base) == 2
    assert stockage.dernier_score("L-1", base)["score"] == 55
    assert stockage.dernier_score("inconnu", base) is None


def test_base_en_panne_repond_quand_meme():
    stockage.BASE = Path(tempfile.mkdtemp())  # un dossier, pas un fichier : SQLite échoue
    with patch("api.journal.exception") as journal:
        assert client.post("/score", json={"lead_id": "L-1"}).status_code == 200
    assert journal.called  # la panne est bien écrite dans le journal


def test_batch_donne_les_memes_scores_que_l_api():
    base = nouvelle_base()
    assert noter_fichier(FICHIER, base) == 300
    assert compter(base) == 300
    for brut in pd.read_excel(FICHIER).head(20).to_dict("records"):
        du_batch = stockage.dernier_score(brut["lead_id"], base)
        lead = json.loads(du_batch["inputs"])
        assert client.post("/score", json=lead).json()["score"] == du_batch["score"]


if __name__ == "__main__":
    for nom, test in list(globals().items()):
        if nom.startswith("test_"):
            test()
            print("OK", nom)
