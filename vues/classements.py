"""Page Classements : tableau de chaque championnat et statistiques de buts."""
import pandas as pd
import streamlit as st

import composants as K
from services import ap, classement, table_ligue, equipes
import theme

st.title("Classements")
cl = classement(ap.code_saison())
if not cl:
    st.info("Pas encore de données pour cette saison.")
    st.stop()
fav = st.session_state.get("fav_ligues", [])
divs = [r["div"] for r in cl]
absentes = [ap.CHAMPIONNATS[d].split(" - ")[1] for d in ap.COUPES if d not in divs]
if absentes:
    st.info(" et ".join(absentes) + " : données momentanément indisponibles, nouvel essai dans quelques minutes.")
defaut = divs.index(fav[0]) if fav and fav[0] in divs else 0
div = st.selectbox("Championnat", divs, index=defaut, format_func=lambda d: ap.CHAMPIONNATS[d])
t1, t2, t3 = st.tabs(["Classement", "Buts par équipe", "Championnats les plus prolifiques"])
with t1:
    T = table_ligue(div)
    st.dataframe(pd.DataFrame(T), hide_index=True, width="stretch", height=min(40 + 35 * len(T), 760),
                 column_config={"Forme": st.column_config.TextColumn(help="5 derniers matchs, du plus ancien au plus récent")})
    st.caption("V = victoire, N = nul, D = défaite. Calculé à partir des résultats de la saison en cours.")
with t2:
    eq = equipes(div)
    if eq:
        st.dataframe(pd.DataFrame(eq), hide_index=True, width="stretch",
                     column_config={"% +2,5": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%d%%")})
with t3:
    st.dataframe(pd.DataFrame([{"Championnat": r["nom"], "Matchs": r["n"], "Buts / match": round(r["buts_match"], 2),
                                "+2,5 %": round(100 * r["over25"]), "Les deux marquent %": round(100 * r["btts"])} for r in cl]),
                 hide_index=True, width="stretch",
                 column_config={"+2,5 %": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%d%%"),
                                "Les deux marquent %": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%d%%")})
theme.bandeau_18()
