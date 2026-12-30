"""Tests de la lecture du texte. Aucun appel réel à Gemini. Lancer : python test_texte.py"""
import json
import os
import tempfile
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

import requests

import texte
from score import scorer

# Les tests n'écrivent jamais dans le vrai fichier de réponses.
texte.FICHIER_CACHE = Path(tempfile.mkdtemp()) / "reponses.json"

LEAD = {"lead_id": "L-1", "email_domain_type": "corporate",
        "need_free_text": "Migrating from Mailchimp, about 9k contacts"}


class FausseReponse:
    """Imite la réponse de Gemini."""
    def __init__(self, contenu='{"category": "support"}', code=200):
        self.contenu, self.status_code = contenu, code
        self.ok, self.text, self.elapsed = code < 400, "", timedelta(seconds=0.5)

    def json(self):
        return {"candidates": [{"content": {"parts": [{"text": self.contenu}]}}]}


def avec_gemini(reponse, action, cle="fausse-cle"):
    """Exécute action() avec un faux Gemini. Renvoie (résultat, nombre d'appels)."""
    texte.cache.clear()
    with patch.dict(os.environ, {"GEMINI_API_KEY": cle}), patch("texte.time.sleep"), \
            patch("texte.requests.post", side_effect=reponse) as appel:
        return action(), appel.call_count


def test_mots_cles():
    assert texte.classer_par_mots_cles("test") == "no_content"
    assert texte.classer_par_mots_cles("My account was suspended") == "support"
    assert texte.classer_par_mots_cles("are you hiring resellers?") == "reseller"
    assert texte.classer_par_mots_cles("Can you send me a quote?") == "vague"


def test_v1_ne_change_pas():
    resultat = scorer(LEAD, "aucune")
    assert resultat["score"] == 55 and resultat["score_version"] == "v1-rules"


def test_mots_cles_dans_le_score():
    resultat = scorer(LEAD, "mots_cles")
    assert resultat["score"] == 65 and "concrete project" in resultat["rationale"]


def test_texte_vide_neutre():
    assert scorer({"lead_id": "L-1"}, "mots_cles")["score"] == 40


def test_llm_repond():
    resultat, _ = avec_gemini([FausseReponse()], lambda: scorer(LEAD, "llm"))
    assert resultat["score"] == 25 and resultat["score_version"] == "v2-llm"


def test_llm_en_panne_repli_en_un_seul_essai():
    for panne in [requests.Timeout(), FausseReponse(code=429), FausseReponse(code=503),
                  FausseReponse("pas du json"), FausseReponse('{"category": "inconnue"}')]:
        resultat, appels = avec_gemini([panne], lambda: scorer(LEAD, "llm"))
        assert resultat["score"] == 65 and resultat["score_version"] == "v2-keywords"
        assert appels == 1


def test_batch_reessaie_si_gemini_est_occupe():
    resultat, appels = avec_gemini([FausseReponse(code=429), FausseReponse(code=503), FausseReponse()],
                                    lambda: scorer(LEAD, "llm", en_batch=True))
    assert resultat["score_version"] == "v2-llm" and appels == 3


def test_refus_pas_de_nouvel_essai():
    for code in (400, 403):  # Google répond 400 à une mauvaise clé
        resultat, appels = avec_gemini([FausseReponse(code=code)],
                                        lambda: scorer(LEAD, "llm", en_batch=True))
        assert appels == 1 and resultat["score_version"] == "v2-keywords"


def test_sans_cle_aucun_appel():
    resultat, appels = avec_gemini([], lambda: scorer(LEAD, "llm"), cle="")
    assert resultat["score_version"] == "v2-keywords" and appels == 0


def test_meme_message_envoye_une_seule_fois():
    autre_volume = {**LEAD, "need_free_text": "Migrating from Mailchimp, about 12k contacts"}
    _, appels = avec_gemini([FausseReponse()],
                            lambda: [scorer(LEAD, "llm"), scorer(autre_volume, "llm")])
    assert appels == 1


def test_batch_garde_les_reponses_mais_pas_les_echecs():
    texte.FICHIER_CACHE.unlink(missing_ok=True)
    avec_gemini([FausseReponse(code=500)], lambda: scorer(LEAD, "llm", en_batch=True))
    assert not texte.FICHIER_CACHE.exists()
    avec_gemini([FausseReponse()], lambda: scorer(LEAD, "llm", en_batch=True))
    assert list(json.loads(texte.FICHIER_CACHE.read_text("utf-8")).values()) == ["support"]


def test_reponse_gardee_sans_cle_ni_reseau():
    def action():
        texte.cache["Migrating from Mailchimp, about 0k contacts"] = "project"
        return scorer(LEAD, "llm")

    resultat, appels = avec_gemini([], action, cle="")
    assert resultat["score_version"] == "v2-llm" and appels == 0


def test_seul_le_message_part_chez_google():
    envoye = {}

    def capturer(url, **options):
        envoye.update(options["json"])
        return FausseReponse()

    avec_gemini(capturer, lambda: scorer({**LEAD, "company_name": "Zen Shop"}, "llm"))
    assert "Zen Shop" not in str(envoye) and LEAD["need_free_text"] in str(envoye)


if __name__ == "__main__":
    for nom, test in list(globals().items()):
        if nom.startswith("test_"):
            test()
            print("OK", nom)
