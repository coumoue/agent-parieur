# Agent parieur : combinés « Plus de 2,5 buts »

Application web utilisable sur téléphone et PC. Trois onglets :
- **Combiné** : bouton « Proposer un combiné » (5 matchs par défaut) et « Autre combiné »
  pour en obtenir un nouveau sans les matchs déjà proposés.
- **Championnats** : classement des 22 championnats par buts/match, % de +2,5 et % « les deux marquent ».
- **Fiabilité** : rejoue la saison passée pour voir ce que la méthode aurait vraiment donné.

Fichiers : `app.py` (l'appli), `agent_parieur.py` (le moteur), `requirements.txt`.

## Mettre l'appli en ligne gratuitement (accessible partout)
Avec Streamlit Community Cloud :
1. Mets ces fichiers dans un dépôt GitHub (je peux le créer pour toi si tu connectes GitHub).
2. Va sur https://share.streamlit.io, connecte-toi avec GitHub.
3. « Create app » → choisis le dépôt → fichier principal `app.py` → « Deploy ».
4. Tu obtiens une adresse du type `https://agent-parieur.streamlit.app` : ouvre-la sur ton
   téléphone et ajoute-la à l'écran d'accueil.

## Lancer sur ton PC uniquement
```
pip install streamlit
streamlit run app.py
```
Version ligne de commande, sans interface : `python agent_parieur.py combine`.

## Comment ça marche
- Données gratuites de football-data.co.uk (résultats et cotes), rafraîchies toutes les 3 h.
  Le calendrier des matchs à venir est mis à jour le mardi et le vendredi.
- Pour chaque match : force offensive et défensive des deux équipes (domicile / extérieur),
  saison en cours + saison précédente avec un poids plus faible, puis loi de Poisson
  pour la probabilité de 3 buts ou plus.
- Mélange 50/50 avec la probabilité des bookmakers (marge retirée), car les cotes
  contiennent beaucoup d'information (blessures, compositions...).
- Sélection : les matchs les plus probables, cote >= 1,30, une seule fois chaque équipe,
  2 matchs maximum par championnat. Tout se règle dans « Réglages ».

## À savoir
Un combiné de 5 matchs perd la grande majorité du temps : à 65 % par match, il passe
environ 1 fois sur 9. Regarde l'onglet Fiabilité avant de miser.
Outil d'analyse uniquement, aucune garantie de gain. Joue de façon responsable.
