"""Questions fréquentes."""
import streamlit as st

import config_app as CFG
import theme

st.title("Questions fréquentes")
FAQ = [
    ("Est-ce que vous prenez les paris ?", f"Non. {CFG.NOM_APP} est un outil d'analyse. Tu places tes paris toi-même, "
     "chez un opérateur agréé dans ton pays."),
    ("Les pronostics sont-ils garantis ?", "Non, aucun pronostic ne l'est. Nous affichons une probabilité pour chaque pari "
     "et notre taux de réussite réel, vérifié sur les matchs passés, pour que tu juges par toi-même."),
    ("D'où viennent les données ?", "Des résultats et des cotes publiés pour 22 championnats européens (football-data.co.uk), "
     "mis à jour deux fois par semaine, plus la Ligue des champions, l'Europa League et la Conference League (ESPN)."),
    ("Qu'est-ce que l'autocritique ?", "Chaque jour, l'appli refait tous ses pronostics de la saison avec les seules informations "
     "disponibles avant chaque match, les compare aux vrais scores et ajuste ses réglages. Les types de paris où elle se "
     "trompe trop sont recalibrés et signalés."),
    ("Pourquoi certaines cotes sont « estimées » ?", "Notre source fournit les vraies cotes pour le 1X2 et le plus/moins de "
     "2,5 buts. Pour les autres paris, nous estimons la cote à partir de notre probabilité : vérifie-la chez ton bookmaker."),
    ("Pourquoi un combiné de 5 matchs passe-t-il rarement ?", "Les probabilités se multiplient : 5 matchs à 70 % donnent "
     "environ 17 % de chances que tout passe. Le ticket affiche toujours cette chance réelle."),
    ("Quelles sont les heures affichées ?", "Toutes les heures sont en GMT, l'heure d'Abidjan."),
    ("Comment payer ?", f"Uniquement par Wave ({CFG.PRIX_PREMIUM}), depuis la page Premium. Tu reçois ensuite ton code "
     "personnel par message."),
    ("Comment activer le Premium ?", f"Après vérification de ton paiement Wave, tu reçois ton code personnel. Entre-le en haut de la page Premium : "
     "le Premium est actif pendant 30 jours."),
    ("Que se passe-t-il après 30 jours ?", "Ton accès repasse automatiquement en mode gratuit. Pour continuer en Premium, "
     "demande un nouveau code. Il n'y a aucun prélèvement automatique."),
    ("Je dois retaper mon code à chaque visite ?", "Non : sur le même appareil, tu restes connecté même si tu "
     "actualises la page. Après 5 minutes sans connexion ni action, ou sur un autre appareil, remets ton code dans "
     "la page Premium (l'autre appareil est alors déconnecté)."),
    ("Puis-je regarder les matchs en direct ?", "La page « Matchs » donne les scores en temps réel et, dans la fiche de "
     "chaque match, les chaînes qui le diffusent légalement (Canal+ Afrique, New World TV...). L'appli ne diffuse pas de vidéo."),
    ("Quels championnats sont couverts par les scores ?", "Environ 220 compétitions : coupes d'Europe et d'Afrique, "
     "sélections, grands championnats européens et leurs divisions inférieures, Amériques, Asie... Certains "
     "championnats africains (dont la Ligue 1 ivoirienne) ne sont pas encore disponibles chez notre fournisseur de scores."),
    ("Puis-je partager mon code ?", "Non, le code est personnel. Un code partagé peut être désactivé."),
]
for q, r in FAQ:
    with st.expander(q):
        st.write(r)
theme.bandeau_18()
