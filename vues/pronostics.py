"""Page Pronostics : les matchs à venir par jour, par catégorie de pari et par championnat."""
import streamlit as st

import acces
import composants as K
import heures as H
from services import ap, ligue
import theme

K = __import__("importlib").reload(K)
H = __import__("importlib").reload(H)

with st.spinner("Analyse des matchs à venir..."):
    C, A, matchs, _ = K.contexte()
fiab = K.fiabilites(C)
PREM = acces.premium()
libres = K.gratuits_du_jour(matchs)
s = st.session_state
fav_l, fav_e = set(s.get("fav_ligues", [])), set(s.get("fav_equipes", []))

st.title("Pronostics")
if not matchs:
    st.warning("Aucun match à venir dans le calendrier pour l'instant. Il est mis à jour le mardi et le vendredi.")
    st.stop()

with st.expander("⭐ Mes favoris" + (f" ({len(fav_l) + len(fav_e)})" if fav_l or fav_e else ""),
                 expanded=False):
    toutes_eq = sorted({e for m in matchs for e in (m["dom"], m["ext"])} | fav_e)
    s["fav_ligues"] = st.multiselect("Championnats suivis", list(ap.CHAMPIONNATS), default=sorted(fav_l),
                                     format_func=lambda d: ap.CHAMPIONNATS[d], placeholder="Choisir des championnats")
    s["fav_equipes"] = st.multiselect("Équipes suivies", toutes_eq, default=sorted(fav_e),
                                      placeholder="Choisir des équipes")
    st.caption("Active « Pour vous » pour ne voir que leurs matchs. Les favoris sont gardés pendant ta visite.")
    fav_l, fav_e = set(s["fav_ligues"]), set(s["fav_equipes"])

recherche = st.text_input("Rechercher une équipe ou un championnat", placeholder="Rechercher une équipe ou un championnat",
                          label_visibility="collapsed")
jours = sorted({m["date"] for m in matchs})
j = st.segmented_control("Jour", ["Tous"] + jours, default=jours[0], label_visibility="collapsed",
                         format_func=lambda d: d if d == "Tous" else ap.jour(d), key="p_jour") or jours[0]
cat = st.pills("Catégorie", list(K.CATEGORIES), default="Meilleur pari", label_visibility="collapsed",
               key="p_cat") or "Meilleur pari"
c1, c2, c3 = st.columns([2, 2, 1.4])
lig = c1.multiselect("Championnats", sorted({m["div"] for m in matchs}, key=lambda d: A["top"].index(d)),
                     format_func=ligue, placeholder="Tous les championnats", label_visibility="collapsed")
tri = c2.selectbox("Tri", ["Par championnat", "Plus sûrs d'abord", "Par heure", "Plus fiables d'abord"],
                   label_visibility="collapsed")
pour_vous = c3.toggle("Pour vous", help="Seulement tes championnats et équipes favoris (voir « Mes favoris »)",
                      disabled=not (fav_l or fav_e))
hl = lambda m: ap.heure_locale(m["date"], m["heure"])  # noqa: E731
ok_h = H.filtre("p_h", [hl(m) for m in matchs if j == "Tous" or m["date"] == j])

q = recherche.strip().lower()
vue = [m for m in matchs if (j == "Tous" or m["date"] == j) and (not lig or m["div"] in lig)
       and (not q or q in m["dom"].lower() or q in m["ext"].lower() or q in ap.CHAMPIONNATS[m["div"]].lower())
       and (not pour_vous or m["div"] in fav_l or m["dom"] in fav_e or m["ext"] in fav_e) and ok_h(hl(m))]
paires = [(m, K.pari_categorie(m, cat, C)) for m in vue]
paires = [(m, mp) for m, mp in paires if mp]

verrous = set() if PREM else {id(m) for m, _ in paires if id(m) not in libres}
st.markdown(K.LEGENDE, unsafe_allow_html=True)
st.caption(f"{len(paires)} match(s) · catégorie : {cat}" + ("" if PREM else
           " · Mode gratuit : 3 pronostics offerts par jour, les autres sont réservés au Premium."))
offerts = [(m, mp) for m, mp in paires if id(m) not in verrous] if not PREM else []
if offerts:
    st.markdown("<div class='ligue-tete'>🎁 Pronostics offerts<span>" + str(len(offerts)) + "</span></div>"
                + "".join(K.ligne_match(m, mp, fiab) for m, mp in offerts), unsafe_allow_html=True)
if not paires:
    st.info("Aucun match pour ces filtres.")
elif tri == "Par championnat":
    K.liste_par_ligue(paires, A["top"], fiab, verrous)
else:
    cle = {"Plus sûrs d'abord": lambda x: -x[1]["p"], "Par heure": lambda x: (x[0]["date"], x[0]["heure"]),
           "Plus fiables d'abord": lambda x: -(fiab.get(x[1]["code"]) or 0)}[tri]
    if not PREM:  # en gratuit, le tri ne doit pas révéler les pronostics verrouillés
        cle = lambda x: (id(x[0]) in verrous, x[0]["date"], x[0]["heure"])
    st.markdown("".join(K.ligne_match(m, mp, fiab, verrou=id(m) in verrous) for m, mp in sorted(paires, key=cle)),
                unsafe_allow_html=True)
st.divider()
if PREM:
    K.selecteur_fiche(paires, fiab, "prono")
else:
    acces.mur("Fiches de match, toutes les catégories et tous les pronostics",
              "Débloque les pronostics de tous les matchs, les fiches complètes (forme, confrontations, 30 types de paris) "
              "et les tickets du jour.")
theme.bandeau_18()
