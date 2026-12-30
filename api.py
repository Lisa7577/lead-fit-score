"""Service de scoring. Lancer : uvicorn api:app   puis ouvrir http://127.0.0.1:8000/docs"""
import logging
import sqlite3
from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel, Field

import stockage
from score import scorer

app = FastAPI(title="Lead fit score")
journal = logging.getLogger("uvicorn.error")


class Lead(BaseModel):
    """Seul lead_id est obligatoire. Les autres champs acceptent n'importe quelle valeur :
    un formulaire mal rempli doit recevoir un score, pas une erreur.
    Un champ inconnu, comme les colonnes grises, est ignoré."""
    lead_id: str = Field(min_length=1)
    created_at: Any = None
    company_name: Any = None
    country: Any = None
    company_size: Any = None
    industry: Any = None
    job_title: Any = None
    email_domain_type: Any = None
    contacts_in_account: Any = None
    current_monthly_spend_eur: Any = None
    need_free_text: Any = None


class Resultat(BaseModel):
    score: int
    rationale: str
    score_version: str


@app.post("/score")
def score(lead: Lead) -> Resultat:
    brut = lead.model_dump()
    resultat = scorer(brut)
    try:
        stockage.enregistrer([(brut, resultat)], stockage.BASE)
    except sqlite3.Error:
        # Base en panne : on répond quand même, pour ne pas bloquer le routage.
        # L'erreur est dans le journal, et le batch permet de rattraper le lead.
        journal.exception("Score non enregistré pour le lead %s", brut["lead_id"])
    return Resultat(**resultat)
