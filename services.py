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


@st.cache_resource
def _version_donnees():
    return {"v": None}


# Les résultats en cache ne dépendent pas de la liste des championnats : quand elle change
# (ex. ajout des coupes d'Europe), on vide le cache pour ne pas afficher l'ancienne liste.
_sig = ",".join(sorted(ap.CHAMPIONNATS)) + getattr(ap, "VERSION_DONNEES", "")
if _version_donnees()["v"] != _sig:
    st.cache_data.clear()
    _version_donnees()["v"] = _sig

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
def table_ligue(div):
    """Classement du championnat (3 points la victoire)."""
    t = {}
    for m in ap.charger_resultats(div, ap.code_saison()):
        for eq, bp, bc in ((m["dom"], m["bd"], m["be"]), (m["ext"], m["be"], m["bd"])):
            r = t.setdefault(eq, {"MJ": 0, "V": 0, "N": 0, "D": 0, "BP": 0, "BC": 0, "f": []})
            res = "V" if bp > bc else ("N" if bp == bc else "D")
            r["MJ"] += 1; r[res] += 1; r["BP"] += bp; r["BC"] += bc; r["f"].append(res)
    lignes = [{"Équipe": eq, "MJ": r["MJ"], "V": r["V"], "N": r["N"], "D": r["D"], "BP": r["BP"], "BC": r["BC"],
               "Diff": r["BP"] - r["BC"], "Pts": 3 * r["V"] + r["N"], "Forme": " ".join(r["f"][-5:])}
              for eq, r in t.items()]
    lignes.sort(key=lambda l: (-l["Pts"], -l["Diff"], -l["BP"]))
    return [{"#": i, **l} for i, l in enumerate(lignes, 1)]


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




# ----------------------------------------------------------------------------- préchauffage

@st.cache_resource
def prechauffer():
    """Lance une seule fois par serveur un fil de fond qui garde les calculs lourds prêts (pronostics,
    autocritique, matchs du jour et de demain) : les visiteurs n'attendent plus le premier calcul."""
    import threading
    import time as _t
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo

    def boucle():
        _t.sleep(5)
        while True:
            try:
                import composants
                composants.contexte()
            except Exception as e:  # noqa: BLE001
                print(f"préchauffage pronostics : {e}")
            try:
                import direct
                auj = datetime.now(ZoneInfo("Africa/Abidjan")).date()
                for d in (auj, auj + timedelta(days=1)):
                    direct.matchs_du_jour(d)
            except Exception as e:  # noqa: BLE001
                print(f"préchauffage matchs : {e}")
            _t.sleep(300)

    threading.Thread(target=boucle, daemon=True, name="prechauffage").start()
    return True
