"""Page En direct : le programme de tous les matchs du jour, toutes compétitions, avec les scores en direct."""
import importlib
from datetime import timedelta

import streamlit as st

import liste_matchs as L
import theme

L = importlib.reload(L)
st.markdown(L.CSS, unsafe_allow_html=True)

st.title("En direct")
auj = L.aujourdhui()
noms = {"Hier": -1, "Aujourd'hui": 0, "Demain": 1}
choix = st.segmented_control("Jour", list(noms), default="Aujourd'hui", label_visibility="collapsed",
                             key="dz_jour") or "Aujourd'hui"
jour = auj + timedelta(days=noms[choix])
st.page_link("vues/calendrier.py", label="Calendrier : 7 jours avant et après", icon=":material/calendar_month:")
L.liste(jour, "dz", L.proche(jour))
L.bloc_tv()
theme.bandeau_18()
