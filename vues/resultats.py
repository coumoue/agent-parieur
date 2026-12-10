"""Page Résultats : l'historique des pronostics, des tickets et des combinés proposés, gagnés et perdus."""
import json
from collections import defaultdict

import pandas as pd
import streamlit as st

import composants as K
from services import ap, M, recents, esc, ligue
import theme

K = __import__("importlib").reload(K)

st.title("Résultats")
duree = st.segmented_control("Période", [7, 14, 30], default=7, format_func=lambda n: f"{n} jours",
                             label_visibility="collapsed", key="r_duree") or 7
with st.spinner("Vérification des pronostics sur les vrais scores..."):
    C, A, _, top_divs = K.contexte()
    R = recents(top_divs, json.dumps(C["reglages"], sort_keys=True), json.dumps(C.get("fiabilite", {}), sort_keys=True), duree)
fiab = K.fiabilites(C)
if not R:
    st.info("Pas encore de matchs joués à vérifier.")
    st.stop()

ok = sum(r["ok"] for r in R)
forts = [r for r in R if theme.niveau(r["p"]) == "haut"]
ok_f = sum(r["ok"] for r in forts)
st.markdown(f"""<div class='perf'><div><b>{ok}/{len(R)}</b>pronostics gagnants</div>
<div><b>{ok / len(R):.0%}</b>taux de réussite</div>
<div><b>{(f"{ok_f / len(forts):.0%}" if forts else "–")}</b>en confiance forte ({len(forts)})</div>
<div><b>{R[-1]['date']:%d/%m} → {R[0]['date']:%d/%m}</b>période</div></div>""", unsafe_allow_html=True)
st.caption(f"Pour chaque match joué des {duree} derniers jours de données : le pari que j'aurais conseillé, calculé "
           "seulement avec les matchs joués avant, puis vérifié sur le vrai score. Rien n'est arrangé après coup.")

t_liste, t_tick, t_type, t_jour = st.tabs(["Pronostics", "Tickets et combinés", "Par type de pari", "Par jour"])
with t_liste:
    a, b = st.columns(2)
    filtre = a.segmented_control("Afficher", ["Tous", "Gagnés", "Perdus"], default="Tous",
                                 label_visibility="collapsed", key="r_filtre") or "Tous"
    lig = b.multiselect("Championnats", sorted({r["div"] for r in R}), format_func=ligue,
                        placeholder="Tous les championnats", label_visibility="collapsed")
    vus = [r for r in R if (filtre == "Tous" or (r["ok"] if filtre == "Gagnés" else not r["ok"]))
           and (not lig or r["div"] in lig)]
    for d in sorted({r["date"] for r in vus}, reverse=True):
        lot = [r for r in vus if r["date"] == d]
        st.markdown(f"<div class='ligue-tete'>{ap.jour(d)}<span>{sum(r['ok'] for r in lot)}/{len(lot)}</span></div>"
                    + "".join(K.ligne_match(r, r, fiab, (r["bd"], r["be"]), r["ok"]) for r in lot),
                    unsafe_allow_html=True)
with t_tick:
    K.historique_tickets(R, C, fiab, "r")
with t_type:
    par = defaultdict(lambda: [0, 0])
    for r in R:
        par[r["code"]][0] += 1; par[r["code"]][1] += r["ok"]
    df = pd.DataFrame([{"Type de pari": M.MARCHES[c]["nom"], "Conseillé": n, "Gagnés": g,
                        "Réussite": round(100 * g / n), "Fiabilité (saison)": round(100 * fiab[c]) if c in fiab else None}
                       for c, (n, g) in sorted(par.items(), key=lambda x: -x[1][0])])
    st.dataframe(df, hide_index=True, width="stretch",
                 column_config={"Réussite": st.column_config.ProgressColumn("Réussite %", min_value=0, max_value=100, format="%d%%"),
                                "Fiabilité (saison)": st.column_config.NumberColumn("Fiabilité saison %", format="%d%%")})
    st.caption("Réussite sur la période choisie, et taux de fiabilité mesuré par l'autocritique sur toute la saison.")
with t_jour:
    pj = defaultdict(lambda: [0, 0])
    for r in R:
        pj[r["date"]][0] += 1; pj[r["date"]][1] += r["ok"]
    st.dataframe(pd.DataFrame([{"Jour": ap.jour(d), "Pronostics": n, "Gagnés": g, "Réussite": round(100 * g / n)}
                               for d, (n, g) in sorted(pj.items(), reverse=True)]), hide_index=True, width="stretch",
                 column_config={"Réussite": st.column_config.ProgressColumn("Réussite %", min_value=0, max_value=100, format="%d%%")})
theme.bandeau_18()
