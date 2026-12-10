"""Page Résultats : l'historique des pronostics, des tickets et des combinés proposés, gagnés et perdus."""
import json
from collections import defaultdict

import pandas as pd
import streamlit as st

import composants as K
from services import ap, M, recents, esc, ligue, f_cfa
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
    T = M.historique_tickets(R, fiab, C.get("fiabilite"))
    if not T:
        st.info("Pas assez de matchs joués sur la période pour recomposer les tickets.")
    else:
        types = list(dict.fromkeys(t["titre"] for t in T))
        lignes = []
        for ti in types:
            lot = [t for t in T if t["titre"] == ti]
            g = [t for t in lot if t["ok"]]
            bilan = sum(1000 * t["cote"] for t in g) - 1000 * len(lot)
            lignes.append({"Ticket": ti, "Proposés": len(lot), "Gagnés": len(g), "Réussite": round(100 * len(g) / len(lot)),
                           "Bilan (1 000 F par ticket)": f"{'+' if bilan >= 0 else '−'}{f_cfa(abs(bilan))}"})
        ok_t = sum(t["ok"] for t in T)
        st.markdown(f"""<div class='perf'><div><b>{ok_t}/{len(T)}</b>tickets gagnants</div>
<div><b>{ok_t / len(T):.0%}</b>taux de réussite</div>
<div><b>{len({t['date'] for t in T})}</b>jours de matchs</div></div>""", unsafe_allow_html=True)
        st.dataframe(pd.DataFrame(lignes), hide_index=True, width="stretch",
                     column_config={"Réussite": st.column_config.ProgressColumn("Réussite %", min_value=0, max_value=100, format="%d%%")})
        a, b = st.columns(2)
        f_t = a.segmented_control("Afficher", ["Tous", "Gagnés", "Perdus"], default="Tous",
                                  label_visibility="collapsed", key="r_filtre_t") or "Tous"
        choix_t = b.multiselect("Tickets", types, placeholder="Tous les tickets", label_visibility="collapsed")
        vus_t = [t for t in T if (f_t == "Tous" or (t["ok"] if f_t == "Gagnés" else not t["ok"]))
                 and (not choix_t or t["titre"] in choix_t)]
        for d in sorted({t["date"] for t in vus_t}, reverse=True):
            lot = [t for t in vus_t if t["date"] == d]
            st.markdown(f"<div class='ligue-tete'>{ap.jour(d)}<span>{sum(t['ok'] for t in lot)}/{len(lot)} gagnés</span></div>",
                        unsafe_allow_html=True)
            for t in lot:
                n_ok = sum(o["ok"] for _, o in t["jambes"])
                etat = "✅ Gagné" if t["ok"] else f"❌ Perdu ({n_ok}/{len(t['jambes'])} bons)"
                with st.expander(f"{etat} · {t['titre']} · cote {t['cote']:.2f}"):
                    st.markdown("".join(K.ligne_match(m, o, fiab, (m["bd"], m["be"]), o["ok"]) for m, o in t["jambes"]),
                                unsafe_allow_html=True)
                    st.caption(f"{len(t['jambes'])} match(s) · chance annoncée que tout passe : {t['p']:.0%} · "
                               f"1 000 F misés → {f_cfa(1000 * t['cote']) if t['ok'] else '0 F'}")
        st.caption("Pour chaque jour joué : le pronostic gratuit, le pari du jour, les trois tickets prêts à jouer "
                   "et le combiné +2,5 buts sur 5 matchs que l'appli composait, avec les mêmes règles que la page "
                   "Tickets et seulement les matchs joués avant. Les cotes sont celles des bookmakers quand elles "
                   "existent, sinon estimées. Les performances passées ne garantissent pas les futures.")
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
