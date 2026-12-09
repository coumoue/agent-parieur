"""Page Calendrier : les matchs joués et à venir, de 7 jours avant à 7 jours après aujourd'hui."""
import importlib
from datetime import timedelta

import streamlit as st

import liste_matchs as L
import theme

L = importlib.reload(L)
st.markdown(L.CSS, unsafe_allow_html=True)

st.title("Calendrier")
auj = L.aujourdhui()
jours = [auj + timedelta(days=k) for k in range(-7, 8)]
abr = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]
jour = st.pills("Jour", jours, default=auj, label_visibility="collapsed", key="cal_jour",
                format_func=lambda d: "Aujourd'hui" if d == auj else f"{abr[d.weekday()]} {d:%d/%m}") or auj
st.caption("Résultats des 7 derniers jours et programme des 7 prochains, toutes compétitions.")
L.liste(jour, f"cal_{jour.isoformat()}", L.proche(jour))
L.bloc_tv()
theme.bandeau_18()
