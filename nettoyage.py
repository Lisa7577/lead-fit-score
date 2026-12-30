"""Nettoyage d'un lead : entrée = le lead brut (dict), sortie = un nouveau dict propre.

La même fonction servira à l'API (un lead) et au batch (un fichier).
"""
import math
import re

# Seules ces colonnes sont recopiées. Les colonnes grises (outcome, deal_id,
# won_mrr_eur) n'y sont pas : elles ne peuvent donc pas arriver jusqu'au score.
CHAMPS_TEXTE = ["lead_id", "created_at", "company_name", "industry",
                "country", "job_title", "need_free_text"]

TAILLES = ["1-10", "11-50", "51-200", "201-1000", "1000+"]
TYPES_EMAIL = ["corporate", "free"]

# Champs dont l'absence sera signalée au commercial.
CHAMPS_A_SIGNALER = ["company_size", "industry", "country", "job_title", "email_domain_type",
                     "contacts_in_account", "current_monthly_spend_eur", "need_free_text"]

# Seuils des contradictions, faciles à modifier.
PETITE_AVEC_TROP_DE_CONTACTS = 50_000
GRANDE_AVEC_PEU_DE_CONTACTS = 200


def lire_texte(valeur):
    """Renvoie le texte sans espaces autour, ou None s'il est vide."""
    if valeur is None or (isinstance(valeur, float) and math.isnan(valeur)):
        return None  # pandas représente une case vide par NaN
    return str(valeur).strip() or None


def lire_choix(valeur, choix_possibles):
    """Renvoie la valeur si elle est dans la liste autorisée, sinon None."""
    texte = lire_texte(valeur)
    return texte if texte in choix_possibles else None


def lire_nombre(valeur):
    """Renvoie un nombre positif ou nul, ou None s'il est absent ou impossible."""
    try:
        nombre = float(valeur)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(nombre) or nombre < 0:
        return None
    return nombre


def contacts_dans_texte(texte):
    """« 8k contacts » ou « 8k customers » donne 8000. « 8k emails/month » est ignoré :
    un nombre d'e-mails envoyés n'est pas un nombre de contacts."""
    trouve = re.search(r"(\d+)k (?:contacts|customers)", texte or "")
    return float(trouve.group(1)) * 1000 if trouve else None


def trouver_contradictions(lead):
    """Liste les contradictions. On signale, on ne corrige rien."""
    taille = lead["company_size"]
    contacts = lead["contacts_in_account"]
    contradictions = []
    if contacts is not None:
        if taille == "1-10" and contacts > PETITE_AVEC_TROP_DE_CONTACTS:
            contradictions.append("petite_entreprise_beaucoup_de_contacts")
        if taille == "1000+" and contacts < GRANDE_AVEC_PEU_DE_CONTACTS:
            contradictions.append("grande_entreprise_peu_de_contacts")
    if taille == "1000+" and lead["job_title"] in ("Student", "Intern"):
        contradictions.append("etudiant_ou_stagiaire_grande_entreprise")
    return contradictions


def nettoyer(brut):
    """Nettoie un lead sans modifier l'original, qui sera stocké tel quel."""
    lead = {champ: lire_texte(brut.get(champ)) for champ in CHAMPS_TEXTE}
    lead["company_size"] = lire_choix(brut.get("company_size"), TAILLES)
    lead["email_domain_type"] = lire_choix(brut.get("email_domain_type"), TYPES_EMAIL)
    lead["contacts_in_account"] = lire_nombre(brut.get("contacts_in_account"))
    lead["current_monthly_spend_eur"] = lire_nombre(brut.get("current_monthly_spend_eur"))

    # Contacts non mesurés : on tente le texte. Sinon ils restent None, jamais 0.
    lead["contacts_lus_dans_texte"] = False
    if lead["contacts_in_account"] is None:
        estimation = contacts_dans_texte(lead["need_free_text"])
        if estimation is not None:
            lead["contacts_in_account"] = estimation
            lead["contacts_lus_dans_texte"] = True

    # Un lead qui paie déjà est un client existant qui veut passer à PRO.
    lead["est_upgrade"] = (lead["current_monthly_spend_eur"] or 0) > 0

    lead["champs_vides"] = [champ for champ in CHAMPS_A_SIGNALER if lead[champ] is None]
    lead["contradictions"] = trouver_contradictions(lead)
    return lead
