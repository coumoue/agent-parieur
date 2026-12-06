# Agent parieur : combinés « Plus de 2,5 buts »

Application web utilisable sur téléphone et PC. Cinq onglets :
- **Combinés** : 3 stratégies (Sécurité, Équilibré, Valeur), ticket avec cote totale, chance de
  réussite et gain pour ta mise, bouton « Autre combiné », et une **fiche détaillée** par match
  (répartition des buts probables, scores probables, 6 derniers matchs, confrontations directes).
- **Tous les matchs** : tous les matchs analysés, filtres par championnat et par jour, et
  constructeur de combiné perso (coche les matchs, le ticket se calcule tout seul).
- **Mes combinés** : combinés enregistrés, résultats vérifiés automatiquement, bilan gagné / perdu,
  sauvegarde et restauration.
- **Championnats** : graphique des championnats par % de +2,5 et tableau des équipes.
- **Autocritique** : à chaque ouverture (et toutes les 3 h), l'appli revérifie toutes ses prédictions
  de la saison sur les vrais scores, mesure ses erreurs, ajuste ses réglages (poids des bookmakers,
  poids de la saison passée, réactivité) et corrige chaque championnat où elle surestime ou
  sous-estime les buts. Elle explique en clair ce qu'elle a appris et montre ses derniers choix vérifiés.
  Tout est recalculé depuis les données : rien à stocker, rien ne se perd.

Fichiers : `app.py` (l'appli), `agent_parieur.py` (le moteur), `requirements.txt`, `.streamlit/config.toml` (couleurs).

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
environ 1 fois sur 9. Regarde l'onglet Autocritique avant de miser.
Outil d'analyse uniquement, aucune garantie de gain. Joue de façon responsable.
