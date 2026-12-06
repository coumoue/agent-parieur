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

# Offres (prix proposés, modifiables)
OFFRES = [
    {"nom": "Découverte", "prix": "Gratuit", "periode": "",
     "avantages": ["1 combiné par jour", "Pronostics 1X2 et plus/moins de 2,5 buts",
                   "Classement des championnats"]},
    {"nom": "Premium", "prix": "2 000 F", "periode": "par semaine", "vedette": True,
     "avantages": ["Combinés illimités", "Les 30 types de paris", "Choix de la date, de l'heure et du nombre de matchs",
                   "Fiches de match complètes", "Autocritique détaillée", "Suivi de mes combinés"]},
    {"nom": "Premium mensuel", "prix": "6 000 F", "periode": "par mois",
     "avantages": ["Tout Premium", "25 % moins cher que 4 semaines", "Support prioritaire sur WhatsApp"]},
]

# Tant que les comptes et le paiement ne sont pas branchés, tout est accessible gratuitement.
PAIEMENT_ACTIF = False

# Assistant IA : mettre la clé ANTHROPIC_API_KEY dans les secrets Streamlit pour activer le mode IA.
IA_ACTIVE = True
