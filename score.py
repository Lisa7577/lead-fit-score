"""Score par points. Aucune colonne grise n'est utilisée.

Chaque critère donne des points ET le morceau de phrase qui les explique :
l'explication ne peut donc jamais contredire le score.
"""
from nettoyage import nettoyer
from texte import classer_par_llm, classer_par_mots_cles

# Comment lire le message libre : "aucune" (v1), "mots_cles" ou "llm".
METHODE_TEXTE = "aucune"

# À changer dès qu'un poids ou un critère change, pour savoir quelle version a noté un lead.
SCORE_VERSIONS = {"aucune": "v1-rules", "mots_cles": "v2-keywords", "llm": "v2-llm"}

POINTS_DE_DEPART = 40

POINTS_EMAIL = {"corporate": 15, "free": -20}

POINTS_TAILLE = {"1-10": -5, "11-50": -5, "51-200": 15, "201-1000": 15, "1000+": 0}

POSTES_DECIDEURS = ["Head of CRM", "Marketing Manager", "Founder & CEO",
                    "Growth Lead", "CMO", "E-commerce Manager"]
POINTS_DECIDEUR = 15
POINTS_AUTRE_POSTE = -25

# Nombre de contacts : 10 points à partir de 50 000, 5 points à partir de 10 000.
GROSSE_BASE, POINTS_GROSSE_BASE = 50_000, 10
BASE_MOYENNE, POINTS_BASE_MOYENNE = 10_000, 5

# Message libre : (points, texte de l'explication) pour chaque catégorie de texte.py.
POINTS_TEXTE = {
    "project": (10, "concrete project in the message"),
    "vague": (0, "no concrete need in the message"),
    "support": (-30, "support request"),
    "job_or_school": (-30, "job seeker or student"),
    "reseller": (-30, "wants to resell, not to use"),
    "free_only": (-30, "only wants the free plan"),
    "no_content": (-30, "empty or test message"),
}

# Textes de l'explication, en anglais comme le cas.
TEXTE_EMAIL = {"corporate": "work email", "free": "free email address"}
TEXTE_VIDE = {"company_size": "company size", "job_title": "job title",
              "email_domain_type": "email type", "contacts_in_account": "contact count"}
TEXTE_CONTRADICTION = {
    "petite_entreprise_beaucoup_de_contacts": "very small company with a very large contact base",
    "grande_entreprise_peu_de_contacts": "large company with very few contacts",
    "etudiant_ou_stagiaire_grande_entreprise": "student or intern at a large company",
}


def noter_criteres(lead):
    """Renvoie une liste de (points, texte), un élément par critère renseigné.
    Un champ vide n'ajoute rien : il vaut donc 0 point."""
    notes = []

    email = lead["email_domain_type"]
    if email is not None:
        notes.append((POINTS_EMAIL[email], TEXTE_EMAIL[email]))

    poste = lead["job_title"]
    if poste in POSTES_DECIDEURS:
        notes.append((POINTS_DECIDEUR, f"decision-maker ({poste})"))
    elif poste is not None:
        notes.append((POINTS_AUTRE_POSTE, f"not a decision-maker ({poste})"))

    taille = lead["company_size"]
    if taille is not None:
        notes.append((POINTS_TAILLE[taille], f"{taille} employees"))

    contacts = lead["contacts_in_account"]
    if contacts is not None:
        if contacts >= GROSSE_BASE:
            notes.append((POINTS_GROSSE_BASE, f"{contacts:,.0f} contacts"))
        elif contacts >= BASE_MOYENNE:
            notes.append((POINTS_BASE_MOYENNE, f"{contacts:,.0f} contacts"))

    return notes


def noter_texte(texte, methode, en_batch):
    """Renvoie (note, méthode vraiment utilisée). Si le LLM échoue, on passe aux
    mots-clés, et la version enregistrée le dira."""
    if methode == "llm":
        categorie = classer_par_llm(texte, en_batch)
        if categorie is not None:
            return POINTS_TEXTE[categorie], "llm"
    return POINTS_TEXTE[classer_par_mots_cles(texte)], "mots_cles"


def expliquer(lead, notes):
    """Écrit l'explication en une phrase, critères les plus forts d'abord."""
    notes = sorted(notes, key=lambda note: abs(note[0]), reverse=True)
    pour = [texte for points, texte in notes if points > 0]
    contre = [texte for points, texte in notes if points < 0]
    vides = [texte for champ, texte in TEXTE_VIDE.items() if champ in lead["champs_vides"]]
    a_verifier = [TEXTE_CONTRADICTION[code] for code in lead["contradictions"]]

    parties = []
    if lead["est_upgrade"]:
        parties.append(f"Upgrade (already pays €{lead['current_monthly_spend_eur']:.0f}/month)")
    if pour:
        parties.append("For: " + ", ".join(pour))
    if contre:
        parties.append("Against: " + ", ".join(contre))
    if vides:
        parties.append("Not provided: " + ", ".join(vides))
    if a_verifier:
        parties.append("To check: " + ", ".join(a_verifier))
    if lead["country"] is not None:
        parties.append(f"Country: {lead['country']} (not scored)")
    return "; ".join(parties) + "."


def scorer(brut, methode=None, en_batch=False):
    """Lead brut (dict) -> score, explication et version."""
    if methode is None:
        methode = METHODE_TEXTE
    lead = nettoyer(brut)
    notes = noter_criteres(lead)
    if methode != "aucune" and lead["need_free_text"] is not None:
        note, methode = noter_texte(lead["need_free_text"], methode, en_batch)
        notes.append(note)
    total = POINTS_DE_DEPART + sum(points for points, _ in notes)
    return {
        "score": max(1, min(100, total)),  # toujours entre 1 et 100
        "rationale": expliquer(lead, notes),
        "score_version": SCORE_VERSIONS[methode],
    }
