# Agent parieur : combinés « Plus de 2,5 buts »

Application web de pronostics utilisable sur téléphone et PC, pour 30 types de paris :
résultat (1X2), double chance, nombre de buts (plus/moins de 0,5 à 4,5), les deux équipes marquent,
buts par équipe, handicap ±1,5 et paris combinés (ex. « domicile gagne et plus de 1,5 buts »).

Cinq onglets :
- **Combiné** : tu choisis le type de pari (ou « meilleur pari de chaque match »), le nombre de matchs
  (1 à 15), la stratégie (Sécurité, Équilibré, Valeur) et, en haut de page, la période des matchs
  (date et heure de coup d'envoi, en GMT). Ticket avec cote totale, chance de réussite
  et gain pour ta mise, fiche détaillée de chaque match avec tous les pronostics.
- **Pronostics** : pronostic complet de chaque match (1/X/2, +2,5, les deux marquent, score probable,
  conseil) et constructeur de combiné perso avec le pari de ton choix pour chaque match.
- **Autocritique** : l'appli revérifie tous ses pronostics de la saison sur les vrais scores, pour
  chaque type de pari, mesure sa fiabilité, ajuste ses réglages, corrige les buts par championnat,
  recalibre chaque pari et écarte ses points faibles. Tout est recalculé : rien ne se perd.
- **Mes combinés** : tes tickets enregistrés, vérifiés automatiquement, avec ton bilan.
- **Championnats** : où l'on marque le plus, et le tableau des équipes.

Cotes : réelles (moyenne des bookmakers) pour 1X2 et plus/moins de 2,5 buts ; estimées pour les
autres paris, à vérifier chez ton bookmaker.

Pages : Accueil, Pronostics, Assistant (dialogue), Tarifs, FAQ, Jeu responsable, Contact, Mentions légales et CGU,
Confidentialité, avec un contrôle d'âge 18+ à l'entrée. Les infos de l'entreprise et les prix se
modifient dans `config_app.py`.

Fichiers : `app.py` (navigation), `vues/` (les pages), `marches.py` (moteur multi-paris et autocritique), `agent_parieur.py` (données et modèle), `requirements.txt`, `.streamlit/config.toml` (couleurs).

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
- 81 compétitions analysées chaque jour, toutes sans exception : les 22 championnats et 5 championnats « extra »
  de football-data.co.uk, plus tous les championnats et coupes continentales de clubs de l'API ESPN (Amériques,
  Asie, Afrique, féminines...). Flashscore interdit la reprise automatique de ses données : il n'est pas utilisé.
- Ligue des champions, Europa League et Conference League : API publique d'ESPN (gratuite, sans clé). Ces coupes sont
  toujours analysées, même hors du top des championnats. Cotes réelles seulement quand ESPN les publie.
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

## Assistant (boîte de dialogue)
Page « Assistant » : tu écris ta demande en français (« 4 matchs plus de 2,5 buts demain après 18h »,
« les mêmes paris mais d'autres matchs », « qu'as-tu appris ? ») et il propose un combiné à partir des
pronostics et de l'autocritique du moment.
- **Mode intégré** (gratuit, actif par défaut) : comprend les demandes courantes.
- **Mode IA** (Claude, payant à l'usage) : comprend toutes les demandes et discute librement. Pour
  l'activer, ajoute dans Streamlit Cloud (Manage app > Settings > Secrets) :
  `ANTHROPIC_API_KEY = "ta-clé"`. Le modèle se règle dans `assistant.py` (MODELE_IA).
