"""Page Tickets : pari du jour, pronostic gratuit et tickets prêts à jouer (sûr, cote moyenne, grosse cote)."""
import math
from datetime import date

import streamlit as st

import acces
import composants as K
import config_app as CFG
import heures as H
from services import ap, M, esc, f_cfa
import theme

K = __import__("importlib").reload(K)
H = __import__("importlib").reload(H)

with st.spinner("Préparation des tickets du jour..."):
    C, A, matchs, top_divs = K.contexte()
fiab = K.fiabilites(C)
mauvais = {c for c, v in C.get("fiabilite", {}).items() if v is not None and v < 0}

st.title("Tickets")
vue = st.segmented_control("Vue", ["Tickets à venir", "Résultats des 7 derniers jours"], default="Tickets à venir",
                           label_visibility="collapsed", key="t_vue") or "Tickets à venir"
if vue != "Tickets à venir":
    with st.spinner("Vérification des tickets passés sur les vrais scores..."):
        R = K.recents_contexte(C, top_divs, 7)
    K.historique_tickets(R, C, fiab, "t")
    st.page_link("vues/resultats.py", label="Résultats sur 14 ou 30 jours et pronostics match par match",
                 icon=":material/arrow_forward:")
    theme.bandeau_18()
    st.stop()
prem = ""
PREM = acces.premium()
if not matchs:
    st.warning("Aucun match à venir dans le calendrier pour l'instant. Il est mis à jour le mardi et le vendredi.")
    st.stop()

jours = sorted({m["date"] for m in matchs})
j = st.segmented_control("Jour", jours, default=jours[0], format_func=ap.jour, label_visibility="collapsed",
                         key="t_jour") or jours[0]
hl = lambda m: ap.heure_locale(m["date"], m["heure"])  # noqa: E731
du_jour = [m for m in matchs if m["date"] == j]
ok_h = H.filtre("t_h", [hl(m) for m in du_jour])
tous_du_jour = len(du_jour)
du_jour = [m for m in du_jour if ok_h(hl(m))]
if len(du_jour) < tous_du_jour:
    st.caption(f"Tickets composés seulement avec les {len(du_jour)} match(s) sur {tous_du_jour} qui commencent "
               "aux heures choisies.")


def bloc_ticket(titre, sous_titre, choix, premium=True):
    st.markdown(f"<div class='vedette-tip'><h4>{esc(titre)}{' <span class=prem>PREMIUM</span>' if premium else ''}{prem if premium else ''}</h4>"
                f"<div style='color:#8FA3B8;font-size:.85rem'>{esc(sous_titre)}</div></div>", unsafe_allow_html=True)
    if not choix:
        st.caption("Pas assez de matchs ce jour-là (ou aux heures choisies) pour composer ce ticket.")
        return
    st.markdown("".join(K.ligne_match(m, o, fiab) for m, o in choix), unsafe_allow_html=True)
    cote = math.prod(o["cote"] for _, o in choix)
    p = math.prod(o["p"] for _, o in choix)
    st.markdown(f"<div class='ticket'><div class='l'><div><small>Matchs</small><b>{len(choix)}</b></div>"
                f"<div><small>Cote totale</small><b>{cote:.2f}</b></div><div><small>Chance que tout passe</small><b>{p:.0%}</b></div>"
                f"<div><small>Gain pour 1 000 F</small><b>{f_cfa(1000 * cote)}</b></div></div></div>", unsafe_allow_html=True)
    K.bloc_bookmakers([dict(o, match=m) for m, o in choix], 1000, f"tk_{titre}")


# Pari du jour et pronostic gratuit
gratuit, pari_jour = M.paris_vedette(du_jour, mauvais)

g, d = st.columns(2)
with g:
    st.markdown("<div class='vedette-tip'><h4>Pronostic gratuit</h4><div style='color:#8FA3B8;font-size:.85rem'>"
                "Le plus sûr du jour, offert à tous.</div></div>", unsafe_allow_html=True)
    if gratuit:
        st.markdown(K.ligne_match(*gratuit, fiab), unsafe_allow_html=True)
        K.bloc_bookmakers([dict(gratuit[1], match=gratuit[0])], 1000, "tk_gratuit")
with d:
    st.markdown(f"<div class='vedette-tip'><h4>Pari du jour <span class=prem>PREMIUM</span></h4>"
                f"<div style='color:#8FA3B8;font-size:.85rem'>Meilleur rapport sûreté / cote (cote 1,50 et +).{prem}</div></div>",
                unsafe_allow_html=True)
    if pari_jour:
        st.markdown(K.ligne_match(*pari_jour, fiab, verrou=not PREM), unsafe_allow_html=True)
        if PREM:
            K.bloc_bookmakers([dict(pari_jour[1], match=pari_jour[0])], 1000, "tk_pari_jour")

st.subheader("Tickets prêts à jouer")
if not PREM:
    acces.mur("Tickets réservés aux membres Premium",
              "Ticket sûr, cote moyenne et grosse cote, composés chaque jour avec mes probabilités et le taux de fiabilité.")
    theme.bandeau_18()
    st.stop()
s = st.session_state
ex = s.setdefault("t_exclus", {})
cle_j = str(j) + "|" + H.resume(s.get("t_h_plages") or [], s.get("t_h_precises") or [])
if st.button("Proposer d'autres tickets", help="Écarte les matchs déjà proposés aujourd'hui"):
    ex[cle_j] = ex.get(cle_j, []) + s.get("t_derniers", [])
exclus = set(map(tuple, ex.get(cle_j, [])))
t1, t2, t3 = (M.ticket_cible(du_jour, *t[2:], fiab=fiab, mauvais=mauvais, exclus=exclus) for t in M.TICKETS)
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
