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
     "mis à jour deux fois par semaine."),
    ("Qu'est-ce que l'autocritique ?", "Chaque jour, l'appli refait tous ses pronostics de la saison avec les seules informations "
     "disponibles avant chaque match, les compare aux vrais scores et ajuste ses réglages. Les types de paris où elle se "
     "trompe trop sont recalibrés et signalés."),
    ("Pourquoi certaines cotes sont « estimées » ?", "Notre source fournit les vraies cotes pour le 1X2 et le plus/moins de "
     "2,5 buts. Pour les autres paris, nous estimons la cote à partir de notre probabilité : vérifie-la chez ton bookmaker."),
    ("Pourquoi un combiné de 5 matchs passe-t-il rarement ?", "Les probabilités se multiplient : 5 matchs à 70 % donnent "
     "environ 17 % de chances que tout passe. Le ticket affiche toujours cette chance réelle."),
    ("Quelles sont les heures affichées ?", "Toutes les heures sont en GMT, l'heure d'Abidjan."),
    ("Comment résilier mon abonnement ?", "Les abonnements sont sans engagement : il suffit de ne pas renouveler. "
     "Écris-nous si besoin depuis la page Contact."),
]
for q, r in FAQ:
    with st.expander(q):
        st.write(r)
theme.bandeau_18()
