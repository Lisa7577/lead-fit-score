"""Stockage des scores dans SQLite (une base de données dans un seul fichier).

On ajoute toujours une ligne, on n'en modifie jamais : si un lead est noté deux fois,
les deux scores sont gardés. L'historique sert à comparer les versions du score.
"""
import json
import math
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).parent / "scores.db"

# Champs que le service a le droit de recevoir : ceux du fichier, sans les colonnes grises.
CHAMPS_ENTREE = ["lead_id", "created_at", "company_name", "country", "company_size",
                 "industry", "job_title", "email_domain_type", "contacts_in_account",
                 "current_monthly_spend_eur", "need_free_text"]

CREER_TABLE = """
CREATE TABLE IF NOT EXISTS scores (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    lead_id       TEXT    NOT NULL,
    score         INTEGER NOT NULL,
    rationale     TEXT    NOT NULL,
    score_version TEXT    NOT NULL,
    scored_at     TEXT    NOT NULL,  -- date et heure UTC
    inputs        TEXT    NOT NULL   -- données reçues, brutes, en JSON
)
"""


def copier_entrees(brut):
    """Copie les données reçues, avant nettoyage et sans les colonnes grises."""
    entrees = {}
    for champ in CHAMPS_ENTREE:
        valeur = brut.get(champ)
        if isinstance(valeur, float) and math.isnan(valeur):
            valeur = None  # NaN est la case vide de pandas
        entrees[champ] = valeur
    return entrees


def enregistrer(scores, base=BASE):
    """Enregistre une liste de (lead brut, résultat de scorer).
    Tout est écrit en une fois : en cas d'erreur, rien n'est écrit."""
    maintenant = datetime.now(timezone.utc).isoformat(timespec="seconds")
    lignes = []
    for brut, resultat in scores:
        entrees = json.dumps(copier_entrees(brut), ensure_ascii=False, default=str)
        lignes.append((brut["lead_id"], resultat["score"], resultat["rationale"],
                       resultat["score_version"], maintenant, entrees))

    connexion = sqlite3.connect(base)
    try:
        connexion.execute(CREER_TABLE)
        # Les "?" laissent SQLite insérer les valeurs : pas d'injection SQL possible.
        connexion.executemany(
            "INSERT INTO scores (lead_id, score, rationale, score_version, scored_at, inputs) "
            "VALUES (?, ?, ?, ?, ?, ?)", lignes)
        connexion.commit()  # rien n'est gardé si on n'arrive pas jusqu'ici
    finally:
        connexion.close()


def dernier_score(lead_id, base=BASE):
    """Renvoie le score le plus récent d'un lead, ou None s'il n'a jamais été noté."""
    connexion = sqlite3.connect(base)
    connexion.row_factory = sqlite3.Row  # permet de lire les colonnes par leur nom
    try:
        connexion.execute(CREER_TABLE)
        ligne = connexion.execute(
            "SELECT * FROM scores WHERE lead_id = ? ORDER BY id DESC LIMIT 1", (lead_id,)
        ).fetchone()
    finally:
        connexion.close()
    return dict(ligne) if ligne else None
