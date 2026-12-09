"""Page Matchs : tous les matchs de 7 jours avant à 7 jours après, toutes compétitions, scores en direct."""
import importlib
from datetime import timedelta

import streamlit as st

import liste_matchs as L
import theme

L = importlib.reload(L)
st.markdown(L.CSS, unsafe_allow_html=True)

st.title("Matchs")
auj = L.aujourdhui()
jours = [auj + timedelta(days=k) for k in range(-7, 8)]
abr = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]
jour = st.pills("Jour", jours, default=auj, label_visibility="collapsed", key="mx_jour",
                format_func=lambda d: "Aujourd'hui" if d == auj else f"{abr[d.weekday()]} {d:%d/%m}") or auj
L.liste(jour, f"mx_{jour.isoformat()}", L.proche(jour))
L.bloc_tv()
theme.bandeau_18()
