"""Page Tickets : pari du jour, pronostic gratuit et tickets prêts à jouer (sûr, cote moyenne, grosse cote)."""
import math
from datetime import date

import streamlit as st

import acces
import composants as K
import config_app as CFG
from services import ap, M, esc, f_cfa
import theme

K = __import__("importlib").reload(K)

with st.spinner("Préparation des tickets du jour..."):
    C, A, matchs, _ = K.contexte()
fiab = K.fiabilites(C)
mauvais = {c for c, v in C.get("fiabilite", {}).items() if v is not None and v < 0}

st.title("Tickets")
prem = ""
PREM = acces.premium()
if not matchs:
    st.warning("Aucun match à venir dans le calendrier pour l'instant. Il est mis à jour le mardi et le vendredi.")
    st.stop()

jours = sorted({m["date"] for m in matchs})
j = st.segmented_control("Jour", jours, default=jours[0], format_func=ap.jour, label_visibility="collapsed",
                         key="t_jour") or jours[0]
du_jour = [m for m in matchs if m["date"] == j]


def options(m, cote_min, cote_max):
    out = []
    for c in M.MARCHES:
        if c in mauvais:
            continue
        cote, reelle = m["cotes"][c]
        if cote_min <= cote <= cote_max:
            out.append({"code": c, "p": m["p"][c], "cote": cote, "reelle": reelle})
    return out


def ticket_cible(liste, cible, cote_min, cote_max, p_min, max_matchs, exclus=()):
    cands = []
    for m in liste:
        if (m["dom"], m["ext"]) in exclus:
            continue
        ops = [o for o in options(m, cote_min, cote_max) if o["p"] >= p_min]
        if ops:
            best = max(ops, key=lambda o: o["p"] * (1 + 0.15 * (fiab.get(o["code"]) or 0.6)))
            cands.append((m, best))
    cands.sort(key=lambda x: -x[1]["p"])
    choix, equipes = [], set()
    for m, o in cands:
        if m["dom"] in equipes or m["ext"] in equipes:
            continue
        choix.append((m, o)); equipes |= {m["dom"], m["ext"]}
        if math.prod(x[1]["cote"] for x in choix) >= cible or len(choix) >= max_matchs:
            break
    return choix


def bloc_ticket(titre, sous_titre, choix, premium=True):
    st.markdown(f"<div class='vedette-tip'><h4>{esc(titre)}{' <span class=prem>PREMIUM</span>' if premium else ''}{prem if premium else ''}</h4>"
                f"<div style='color:#8FA3B8;font-size:.85rem'>{esc(sous_titre)}</div></div>", unsafe_allow_html=True)
    if not choix:
        st.caption("Pas assez de matchs ce jour-là pour composer ce ticket.")
        return
    st.markdown("".join(K.ligne_match(m, o, fiab) for m, o in choix), unsafe_allow_html=True)
    cote = math.prod(o["cote"] for _, o in choix)
    p = math.prod(o["p"] for _, o in choix)
    st.markdown(f"<div class='ticket'><div class='l'><div><small>Matchs</small><b>{len(choix)}</b></div>"
                f"<div><small>Cote totale</small><b>{cote:.2f}</b></div><div><small>Chance que tout passe</small><b>{p:.0%}</b></div>"
                f"<div><small>Gain pour 1 000 F</small><b>{f_cfa(1000 * cote)}</b></div></div></div>", unsafe_allow_html=True)


# Pari du jour et pronostic gratuit
tous = [(m, o) for m in du_jour for o in options(m, 1.5, 3.0)]
pari_jour = max(tous, key=lambda x: x[1]["p"]) if tous else None
gratuits = [(m, o) for m in du_jour for o in options(m, 1.25, 2.0)
            if not pari_jour or m is not pari_jour[0]]
gratuit = max(gratuits, key=lambda x: x[1]["p"]) if gratuits else None

g, d = st.columns(2)
with g:
    st.markdown("<div class='vedette-tip'><h4>Pronostic gratuit</h4><div style='color:#8FA3B8;font-size:.85rem'>"
                "Le plus sûr du jour, offert à tous.</div></div>", unsafe_allow_html=True)
    if gratuit:
        st.markdown(K.ligne_match(*gratuit, fiab), unsafe_allow_html=True)
with d:
    st.markdown(f"<div class='vedette-tip'><h4>Pari du jour <span class=prem>PREMIUM</span></h4>"
                f"<div style='color:#8FA3B8;font-size:.85rem'>Meilleur rapport sûreté / cote (cote 1,50 et +).{prem}</div></div>",
                unsafe_allow_html=True)
    if pari_jour:
        st.markdown(K.ligne_match(*pari_jour, fiab, verrou=not PREM), unsafe_allow_html=True)

st.subheader("Tickets prêts à jouer")
if not PREM:
    acces.mur("Tickets réservés aux membres Premium",
              "Ticket sûr, cote moyenne et grosse cote, composés chaque jour avec mes probabilités et le taux de fiabilité.")
    theme.bandeau_18()
    st.stop()
s = st.session_state
ex = s.setdefault("t_exclus", {})
cle_j = str(j)
if st.button("Proposer d'autres tickets", help="Écarte les matchs déjà proposés aujourd'hui"):
    ex[cle_j] = ex.get(cle_j, []) + s.get("t_derniers", [])
exclus = set(map(tuple, ex.get(cle_j, [])))
t1 = ticket_cible(du_jour, 2.0, 1.15, 1.60, 0.70, 4, exclus)
t2 = ticket_cible(du_jour, 5.0, 1.35, 2.20, 0.55, 5, exclus)
t3 = ticket_cible(du_jour, 20.0, 1.60, 3.50, 0.40, 7, exclus)
s.t_derniers = [(m["dom"], m["ext"]) for t in (t1, t2, t3) for m, _ in t]
o1, o2, o3 = st.tabs(["Ticket sûr (cote ≈ 2)", "Cote moyenne (≈ 5)", "Grosse cote (20 et +)"])
with o1:
    bloc_ticket("Ticket sûr", "Les paris les plus probables, pour doubler la mise.", t1)
with o2:
    bloc_ticket("Cote moyenne", "Un bon équilibre entre chance de gagner et gain.", t2)
with o3:
    bloc_ticket("Grosse cote", "Gros gain possible, mais rarement gagnant : petite mise seulement.", t3)
st.caption("Tickets composés automatiquement avec mes probabilités et le taux de fiabilité de chaque type de pari. "
           "Les types de paris que l'autocritique juge peu fiables sont écartés. Pour un combiné entièrement sur "
           "mesure, utilisez « Créer un combiné » dans le menu Plus.")
theme.bandeau_18()
