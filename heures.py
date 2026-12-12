"""Filtre par heure de coup d'envoi (heure GMT d'Abidjan), partagé par les pages Matchs, Pronostics et Tickets.

L'utilisateur choisit une ou plusieurs plages horaires et/ou des heures précises de coup d'envoi.
Un match est gardé s'il commence dans une plage choisie OU à une heure précise choisie.
Rien de choisi = toutes les heures.
"""
import streamlit as st

# Plages proposées : (heure de début incluse, heure de fin exclue)
PLAGES = {
    "Avant 12h": (0, 12),
    "12h – 15h": (12, 15),
    "15h – 18h": (15, 18),
    "18h – 21h": (18, 21),
    "21h et plus": (21, 24),
}


def _minutes(hhmm):
    try:
        h, m = (int(x) for x in str(hhmm).split(":")[:2])
        return h * 60 + m
    except (ValueError, TypeError):
        return None


def garder(hhmm, plages, precises):
    """Vrai si un match qui commence à `hhmm` ("HH:MM") passe le filtre."""
    if not plages and not precises:
        return True
    mn = _minutes(hhmm)
    if mn is None:                      # heure inconnue : écartée dès qu'un filtre est actif
        return False
    if hhmm[:5] in precises:
        return True
    return any(PLAGES[p][0] * 60 <= mn < PLAGES[p][1] * 60 for p in plages if p in PLAGES)


def resume(plages, precises):
    morceaux = [p for p in PLAGES if p in plages] + sorted(precises)
    return ", ".join(morceaux)


def filtre(cle, heures_dispo=()):
    """Affiche le filtre (replié) et renvoie une fonction hhmm -> bool.
    `heures_dispo` : heures de coup d'envoi présentes ("HH:MM"), proposées comme heures précises."""
    s = st.session_state
    k_p, k_h = f"{cle}_plages", f"{cle}_precises"
    dispo = sorted({h[:5] for h in heures_dispo if _minutes(h) is not None})
    # une heure précise choisie qui n'existe plus ce jour-là est retirée (sinon le widget plante)
    if k_h in s:
        s[k_h] = [h for h in s[k_h] if h in dispo]
    actifs = len(s.get(k_p) or []) + len(s.get(k_h) or [])
    titre = "🕒 Filtrer par heure" + (f" · {resume(s.get(k_p) or [], s.get(k_h) or [])}" if actifs else "")
    with st.expander(titre, expanded=bool(actifs)):
        plages = st.pills("Plages horaires", list(PLAGES), selection_mode="multi", key=k_p,
                          help="Choisis une ou plusieurs plages. Rien de choisi = toutes les heures.") or []
        precises = st.multiselect("Heures précises de coup d'envoi", dispo, key=k_h,
                                  placeholder="Choisir une ou plusieurs heures") if dispo else []
        st.caption("Heures GMT (heure d'Abidjan). Un match est affiché s'il commence dans une plage choisie "
                   "ou à une heure précise choisie.")
        if actifs and st.button("Effacer le filtre", key=f"{cle}_raz", type="tertiary"):
            s.pop(k_p, None)
            s.pop(k_h, None)
            st.rerun()
    plages, precises = list(plages), set(precises)
    return lambda hhmm: garder(hhmm, plages, precises)
