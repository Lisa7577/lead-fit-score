"""Tests du nettoyage. Lancer : python test_nettoyage.py"""
from pathlib import Path

import pandas as pd

from nettoyage import nettoyer

FICHIER = Path(__file__).parent / "data" / "FDE use case - Data.xlsx"

LEAD = {
    "lead_id": "L-1", "created_at": "2026-07-27", "company_name": "Zen Shop",
    "country": "FR", "company_size": "51-200", "industry": "Retail", "job_title": "CMO",
    "email_domain_type": "corporate", "contacts_in_account": 1793,
    "current_monthly_spend_eur": 0, "need_free_text": "Can you send me a quote?",
}


def lead_avec(**changements):
    return nettoyer({**LEAD, **changements})


def test_lead_complet():
    lead = nettoyer(LEAD)
    assert lead["champs_vides"] == []
    assert lead["contradictions"] == []
    assert lead["est_upgrade"] is False


def test_lead_vide_ne_plante_pas():
    lead = nettoyer({})
    assert lead["contacts_in_account"] is None
    assert len(lead["champs_vides"]) == 8


def test_valeurs_invalides_deviennent_vides():
    assert lead_avec(company_size="énorme")["company_size"] is None
    assert lead_avec(job_title="   ")["job_title"] is None
    assert lead_avec(contacts_in_account=-5)["contacts_in_account"] is None
    assert lead_avec(contacts_in_account="abc")["contacts_in_account"] is None
    assert lead_avec(contacts_in_account=float("nan"))["contacts_in_account"] is None


def test_zero_contact_est_different_de_vide():
    lead = lead_avec(contacts_in_account=0)
    assert lead["contacts_in_account"] == 0
    assert "contacts_in_account" not in lead["champs_vides"]


def test_contacts_lus_dans_le_texte():
    lead = lead_avec(contacts_in_account=None, need_free_text="about 9k contacts")
    assert lead["contacts_in_account"] == 9000 and lead["contacts_lus_dans_texte"]
    # Un volume d'e-mails n'est pas un nombre de contacts.
    lead = lead_avec(contacts_in_account=None, need_free_text="We send 9k emails/month")
    assert lead["contacts_in_account"] is None
    # Une vraie mesure n'est jamais remplacée par le texte.
    assert lead_avec(need_free_text="9k contacts")["contacts_in_account"] == 1793


def test_upgrade():
    assert lead_avec(current_monthly_spend_eur=49)["est_upgrade"] is True


def test_contradiction_signalee_sans_correction():
    lead = lead_avec(company_size="1-10", contacts_in_account=292751)
    assert lead["contradictions"] == ["petite_entreprise_beaucoup_de_contacts"]
    assert lead["company_size"] == "1-10" and lead["contacts_in_account"] == 292751


def test_colonnes_grises_retirees():
    lead = lead_avec(outcome="won", deal_id="D-1", won_mrr_eur=58)
    assert not {"outcome", "deal_id", "won_mrr_eur"} & set(lead)


def test_original_intact():
    brut = {**LEAD, "job_title": " CMO "}
    nettoyer(brut)
    assert brut["job_title"] == " CMO "


def test_sur_les_300_leads():
    leads = [nettoyer(brut) for brut in pd.read_excel(FICHIER).to_dict("records")]
    assert len(leads) == 300
    assert sum(lead["contacts_lus_dans_texte"] for lead in leads) == 4
    assert sum(lead["contacts_in_account"] is None for lead in leads) == 14
    assert sum(lead["est_upgrade"] for lead in leads) == 79
    contradictions = [c for lead in leads for c in lead["contradictions"]]
    assert contradictions.count("petite_entreprise_beaucoup_de_contacts") == 4
    assert contradictions.count("grande_entreprise_peu_de_contacts") == 7
    assert contradictions.count("etudiant_ou_stagiaire_grande_entreprise") == 12


if __name__ == "__main__":
    tests = [f for nom, f in list(globals().items()) if nom.startswith("test_")]
    for test in tests:
        test()
        print("OK", test.__name__)
