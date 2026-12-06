"""Données en cache et petites fonctions partagées entre les pages."""
import importlib
import json

import streamlit as st

import agent_parieur as ap
import marches as M

# Recharge le moteur : après une mise à jour du code sur le serveur, l'ancienne version
# resterait sinon en mémoire.
ap = importlib.reload(ap)
M = importlib.reload(M)
ap.CACHE_HEURES = 3

# ----------------------------------------------------------------------------- données (en cache)

@st.cache_data(ttl=3 * 3600, show_spinner=False)
def critique(divs):
    return M.autocritique(list(divs))


@st.cache_data(ttl=3 * 3600, show_spinner=False)
def analyse(top, jours, reglages_json):
    return M.analyser(top, jours, json.loads(reglages_json))


@st.cache_data(ttl=3 * 3600, show_spinner=False)
def recents(divs, reglages_json, fiab_json, jours=7):
    return M.resultats_recents(list(divs), json.loads(reglages_json), json.loads(fiab_json), jours)


@st.cache_data(ttl=3 * 3600, show_spinner=False)
def historique_ligue(div):
    return ap.matchs_ligue(div)


@st.cache_data(ttl=3 * 3600, show_spinner=False)
def classement(saison):
    return ap.stats_championnats(saison)


@st.cache_data(ttl=3 * 3600, show_spinner=False)
def equipes(div):
    return ap.stats_equipes(div)


@st.cache_data(ttl=3 * 3600, show_spinner=False)
def resultat(div, d, dom, ext):
    return ap.resultat_match(div, d, dom, ext)


def esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def ligue(div, court=True):
    nom = ap.CHAMPIONNATS[div]
    return nom.split(" - ")[1] if court else nom


def f_cfa(x):
    return f"{x:,.0f} F".replace(",", " ")


def nom_pari(code):
    return M.MARCHES[code]["nom"] if code in M.MARCHES else "Meilleur pari de chaque match"


def cle_match(m):
    return f"{m['div']}|{m['date']}|{m['dom']}|{m['ext']}"


