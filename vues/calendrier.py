"""Page Calendrier : les matchs joués et à venir, de 7 jours avant à 7 jours après aujourd'hui."""
import importlib
from datetime import timedelta

import streamlit as st

import liste_matchs as L
import theme

L = importlib.reload(L)
st.markdown(L.CSS, unsafe_allow_html=True)
demande = L.lire_lien()

st.title("Calendrier")
auj = L.aujourdhui()
jours = [auj + timedelta(days=k) for k in range(-7, 8)]
if demande and demande[2] in jours:
    st.session_state["cal_jour"] = demande[2]
abr = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]
jour = st.pills("Jour", jours, default=None if "cal_jour" in st.session_state else auj, label_visibility="collapsed", key="cal_jour",
                format_func=lambda d: "Aujourd'hui" if d == auj else f"{abr[d.weekday()]} {d:%d/%m}") or auj
st.caption("Résultats des 7 derniers jours et programme des 7 prochains, toutes compétitions.")
if demande:
    L.ouvrir_fiche(demande)
L.liste(jour, f"cal_{jour.isoformat()}", L.proche(jour))
L.bloc_tv()
theme.bandeau_18()
