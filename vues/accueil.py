"""Page d'accueil."""
import streamlit as st

import composants as K
import config_app as CFG
import direct as D
import theme
from services import ap, M, esc, ligue

# La page s'affiche d'abord sans attendre les calculs ; les pronostics arrivent ensuite (souvent déjà en cache).

st.markdown(f"""<div class="land"><div class="terrain"></div>
<h1>Des pronostics foot qui apprennent de leurs erreurs</h1>
<p>{esc(CFG.NOM_APP)} analyse {len(ap.CHAMPIONNATS)} championnats, estime {len(M.MARCHES)} types de paris pour chaque match
et compose tes combinés sur mesure. Chaque jour, il revérifie ses anciens pronostics et se corrige.</p>
<div class="chiffres"><div><b>{len(M.MARCHES)}</b>types de paris</div><div><b>{len(ap.CHAMPIONNATS)}</b>championnats suivis</div>
<div><b>{len(D.COMPETITIONS)}</b>compétitions en direct</div><div><b>24 h/24</b>autocritique</div></div></div>""",
            unsafe_allow_html=True)
c1, c2 = st.columns(2)
c1.page_link("vues/pronostics.py", label="Pronostics du jour", icon=":material/sports_soccer:", width="stretch")
c2.page_link("vues/tickets.py", label="Tickets et pari du jour", icon=":material/confirmation_number:", width="stretch")
c3, c4 = st.columns(2)
c3.page_link("vues/resultats.py", label="Résultats vérifiés", icon=":material/task_alt:", width="stretch")
c4.page_link("vues/classements.py", label="Classements", icon=":material/leaderboard:", width="stretch")
st.page_link("vues/matchs.py", label="Matchs du jour et scores en direct", icon=":material/live_tv:", width="stretch")

st.subheader("Pourquoi c'est différent")
st.markdown("""<div class="atouts">
<div class="atout"><b>Tous les paris</b><span>1X2, double chance, plus/moins de buts, les deux marquent, handicap,
paris combinés : 30 pronostics par match.</span></div>
<div class="atout"><b>Combinés sur mesure</b><span>Choisis un ou plusieurs types de paris, le nombre de matchs, la date et l'heure :
le combiné se construit tout seul.</span></div>
<div class="atout"><b>Autocritique permanente</b><span>Chaque pronostic passé est vérifié sur le vrai score.
Les erreurs servent à corriger les suivants.</span></div>
<div class="atout"><b>🛡 Taux de fiabilité</b><span>Notre particularité : chaque pronostic affiche le taux de
réussite réel de son type de pari, vérifié sur les vrais scores. Points faibles affichés, rien de caché.</span></div>
</div>""", unsafe_allow_html=True)

# Aperçu : 3 pronostics les plus sûrs à venir (mêmes calculs en cache que la page Pronostics)
with st.spinner("Chargement des pronostics..."):
    C, A, matchs, _ = K.contexte()
matchs = [m for m in matchs if (m["date"] - ap.maintenant_uk().date()).days <= 4]
S = M.selectionner(matchs, M.MEILLEUR, 3, "securite", 0.65, 1.25, fiabilite=C.get("fiabilite"))
if S["choix"]:
    st.subheader("Aperçu des pronostics à venir")
    for c in S["choix"]:
        m = c["match"]
        st.markdown(f"""<div class="carte"{K._go_m(m)}><div class="haut"><span>{ap.jour(m['date'])} · {ap.heure_locale(m['date'], m['heure'])} GMT</span>
<span class="badge">{esc(ligue(m['div'], False))}</span></div>
<div class="corps"><div class="anneau" style="--p:{c['p']*100:.0f}"><span>{c['p']:.0%}</span></div>
<div class="equipes">{K.nom_eq(m, 'dom')}<br>{K.nom_eq(m, 'ext')}</div>
<div class="cote"><small>cote</small><b>{c['cote']:.2f}</b></div></div>
<div class="pari">{esc(M.MARCHES[c['code']]['nom'])}</div></div>""", unsafe_allow_html=True)
    st.page_link("vues/pronostics.py", label="Tous les pronostics du jour", icon=":material/arrow_forward:")

st.subheader("Comment ça marche")
st.markdown("""<div class="etapes">
<div class="etape"><b>On classe les championnats</b><br>Où marque-t-on le plus ? Quelles équipes gagnent à domicile ?
Les données de la saison et de la précédente sont analysées.</div>
<div class="etape"><b>On calcule chaque pari</b><br>Pour chaque match : buts attendus, probabilité de chaque score,
puis de chacun des 30 paris, mélangée aux cotes des bookmakers quand elles existent.</div>
<div class="etape"><b>Tu composes ton combiné</b><br>Type de pari, nombre de matchs, période, stratégie :
tu obtiens la cote totale, la chance de réussite et le gain pour ta mise.</div>
<div class="etape"><b>L'appli se corrige</b><br>Tous les pronostics passés sont revérifiés : réglages ajustés,
championnats corrigés, points faibles écartés.</div>
</div>""", unsafe_allow_html=True)

if C.get("marches"):
    meilleurs = sorted([l for l in C["marches"] if l["reussite"] is not None and l["choix"] >= 30 and l["reel"] < 0.6],
                       key=lambda l: l["reussite"], reverse=True)[:3]
    if meilleurs:
        st.subheader("Résultats vérifiés cette saison")
        cols = st.columns(len(meilleurs))
        for col, l in zip(cols, meilleurs):
            col.metric(l["nom"], f"{l['reussite']:.0%}", help=f"Réussite quand annoncé à 60 % ou plus, sur {l['choix']} pronostics")
        st.caption("Taux mesurés en rejouant la saison : chaque pronostic est refait avec les seules informations "
                   "disponibles avant le match, puis comparé au vrai score. Les performances passées ne garantissent pas les futures.")

theme.bandeau_18()
