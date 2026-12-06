"""Page Favoris : suivre des championnats et des équipes, voir leurs prochains pronostics."""
import streamlit as st

import composants as K
from services import ap, ligue
import theme

K = __import__("importlib").reload(K)
s = st.session_state
st.title("Favoris")
with st.spinner("Chargement..."):
    C, A, matchs, _ = K.contexte()
fiab = K.fiabilites(C)

toutes_eq = sorted({e for m in matchs for e in (m["dom"], m["ext"])} | set(s.get("fav_equipes", [])))
s["fav_ligues"] = st.multiselect("Championnats suivis", list(ap.CHAMPIONNATS), default=s.get("fav_ligues", []),
                                 format_func=lambda d: ap.CHAMPIONNATS[d], placeholder="Choisir des championnats")
s["fav_equipes"] = st.multiselect("Équipes suivies", toutes_eq, default=s.get("fav_equipes", []),
                                  placeholder="Choisir des équipes")
st.caption("Vos favoris passent en premier avec le filtre « Pour vous » de la page Pronostics. Ils sont gardés "
           "pendant votre visite ; les comptes clients permettront de les conserver d'une visite à l'autre.")

fl, fe = set(s["fav_ligues"]), set(s["fav_equipes"])
if fl or fe:
    st.subheader("Prochains matchs de vos favoris")
    paires = [(m, K.pari_categorie(m, "Meilleur pari", C)) for m in matchs
              if m["div"] in fl or m["dom"] in fe or m["ext"] in fe]
    paires = [(m, mp) for m, mp in paires if mp]
    if not paires:
        st.info("Aucun match à venir pour vos favoris dans le calendrier actuel.")
    else:
        st.markdown(K.LEGENDE, unsafe_allow_html=True)
        for d in sorted({m["date"] for m, _ in paires}):
            lot = [(m, mp) for m, mp in paires if m["date"] == d]
            st.markdown(f"<div class='ligue-tete'>{ap.jour(d)}<span>{len(lot)}</span></div>"
                        + "".join(K.ligne_match(m, mp, fiab) for m, mp in lot), unsafe_allow_html=True)
        K.selecteur_fiche(paires, fiab, "fav")
else:
    st.info("Choisissez vos championnats et équipes préférés pour voir leurs prochains pronostics ici.")
theme.bandeau_18()
