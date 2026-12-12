"""Informations de l'entreprise et de l'offre : à compléter avant la commercialisation.
Tout ce qui est écrit ici s'affiche dans les pages Tarifs, Contact et Mentions légales."""

NOM_APP = "Agent parieur"
SLOGAN = "Des pronostics foot qui vérifient leurs propres erreurs."

# Entreprise (obligatoire pour vendre : à remplir après l'immatriculation)
RAISON_SOCIALE = "À compléter (nom de l'entreprise)"
FORME_JURIDIQUE = "À compléter (ex. entreprise individuelle, SARL)"
RCCM = "À compléter (numéro RCCM)"
COMPTE_CONTRIBUABLE = "À compléter (numéro de compte contribuable)"
ADRESSE = "À compléter (adresse, Abidjan, Côte d'Ivoire)"
RESPONSABLE_PUBLICATION = "À compléter (nom du responsable)"
EMAIL_CONTACT = "À compléter (adresse e-mail de contact)"
WHATSAPP = "À compléter (numéro WhatsApp)"
HEBERGEUR = "Streamlit Community Cloud (Snowflake Inc.), États-Unis"

# Offres : deux modes seulement
PRIX_PREMIUM = "5 000 F"
OFFRES = [
    {"nom": "Gratuit", "prix": "0 F", "periode": "sans code",
     "avantages": ["Pronostic gratuit du jour", "3 pronostics détaillés par jour", "Résultats vérifiés",
                   "Classements des championnats", "Favoris"]},
    {"nom": "Premium", "prix": PRIX_PREMIUM, "periode": "par mois (30 jours)", "vedette": True,
     "avantages": ["Tous les pronostics, toutes les catégories", "Pari du jour et tickets (sûr, cote moyenne, grosse cote)",
                   "Fiches de match complètes", "Créateur de combinés sur mesure", "Assistant de dialogue",
                   "Suivi de mes combinés"]},
]
# Paiement : Wave uniquement
MOYENS_PAIEMENT = "Wave"
# Le numéro et le lien de paiement ne s'affichent jamais : ils se règlent dans les secrets Streamlit
#   WAVE_LIEN = "https://pay.wave.com/m/..."   (lien de paiement Wave Business)
#   WHATSAPP_ADMIN = "07xxxxxxxx"              (numéro qui reçoit les preuves de paiement)
WAVE_NUMERO = "0544563341"   # secours si WHATSAPP_ADMIN n'est pas dans les secrets (jamais affiché)
INDICATIF = "225"


def rempli(valeur):
    """Vrai si l'information a été renseignée (les champs non remplis ne s'affichent pas)."""
    return bool(valeur) and not str(valeur).startswith("À compléter")


# Assistant IA : mettre la clé ANTHROPIC_API_KEY dans les secrets Streamlit pour activer le mode IA.
IA_ACTIVE = True

# Bookmakers (option « Parier sur Betclic / 1xBet » de Créer un combiné). Adresses modifiables dans les
# secrets Streamlit (LIEN_BETCLIC, LIEN_1XBET), par exemple si un site change d'adresse ou de miroir.
LIEN_BETCLIC = "https://www.betclic.ci"
LIEN_1XBET = "https://1xbet.com/fr/line/football"
