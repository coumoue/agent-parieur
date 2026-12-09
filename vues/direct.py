"""Page En direct : le programme de tous les matchs du jour, toutes compétitions, avec les scores en direct."""
import importlib
from datetime import timedelta

import streamlit as st

import liste_matchs as L
import theme

L = importlib.reload(L)
st.markdown(L.CSS, unsafe_allow_html=True)
demande = L.lire_lien()

st.title("En direct")
auj = L.aujourdhui()
noms = {"Hier": -1, "Aujourd'hui": 0, "Demain": 1}
if demande and (demande[2] - auj).days in noms.values():
    st.session_state["dz_jour"] = next(k for k, v in noms.items() if v == (demande[2] - auj).days)
choix = st.segmented_control("Jour", list(noms), default=None if "dz_jour" in st.session_state else "Aujourd'hui", label_visibility="collapsed",
                             key="dz_jour") or "Aujourd'hui"
jour = auj + timedelta(days=noms[choix])
st.page_link("vues/calendrier.py", label="Calendrier : 7 jours avant et après", icon=":material/calendar_month:")
if demande:
    L.ouvrir_fiche(demande)
L.liste(jour, "dz", L.proche(jour))
L.bloc_tv()
theme.bandeau_18()
