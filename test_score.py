"""Tests du score. Lancer : python test_score.py"""
from score import scorer

BON_LEAD = {
    "lead_id": "L-1", "company_size": "51-200", "job_title": "CMO", "country": "FR",
    "email_domain_type": "corporate", "contacts_in_account": 60_000,
    "current_monthly_spend_eur": 0,
}


def lead_avec(**changements):
    return scorer({**BON_LEAD, **changements})


def test_bon_lead():
    resultat = scorer(BON_LEAD)
    assert resultat["score"] == 95  # 40 + 15 + 15 + 15 + 10
    assert set(resultat) == {"score", "rationale", "score_version"}


def test_mauvais_lead_ne_descend_pas_sous_1():
    # 40 - 20 - 25 - 5 = -10, ramené à 1
    resultat = lead_avec(email_domain_type="free", job_title="Student",
                         company_size="1-10", contacts_in_account=100)
    assert resultat["score"] == 1


def test_lead_vide():
    resultat = scorer({})
    assert resultat["score"] == 40
    assert "Not provided" in resultat["rationale"]


def test_champ_vide_neutre_et_signale():
    resultat = lead_avec(company_size=None)
    assert resultat["score"] == 80  # les 15 points de la taille en moins, aucun malus
    assert "Not provided: company size" in resultat["rationale"]


def test_seuils_de_contacts():
    assert lead_avec(contacts_in_account=50_000)["score"] == 95
    assert lead_avec(contacts_in_account=49_999)["score"] == 90
    assert lead_avec(contacts_in_account=9_999)["score"] == 85


def test_contradiction_signalee_sans_changer_le_score():
    resultat = lead_avec(company_size="1-10")
    assert resultat["score"] == 75
    assert "To check" in resultat["rationale"]


def test_upgrade_sans_point():
    resultat = lead_avec(current_monthly_spend_eur=49)
    assert resultat["score"] == 95
    assert "Upgrade" in resultat["rationale"]


def test_pays_affiche_mais_sans_effet_sur_le_score():
    inde = lead_avec(country="IN")
    assert inde["score"] == lead_avec(country="FR")["score"]
    assert "Country: IN (not scored)" in inde["rationale"]


def test_colonnes_grises_sans_effet():
    assert lead_avec(outcome="won", deal_id="D-1", won_mrr_eur=999) == scorer(BON_LEAD)


if __name__ == "__main__":
    for nom, test in list(globals().items()):
        if nom.startswith("test_"):
            test()
            print("OK", nom)
