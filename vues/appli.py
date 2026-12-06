"""Page Pronostics : combinés sur mesure, pronostics, autocritique, mes combinés, championnats."""
import json
import os
import uuid
from datetime import date, datetime, time, timedelta

import altair as alt
import pandas as pd
import streamlit as st

import services
from services import (ap, M, critique, analyse, recents, historique_ligue, classement, equipes, resultat,
                      esc, ligue, f_cfa, nom_pari, cle_match)
import config_app as CFG
from theme import niveau, risque

COUL = {"haut": "#2EE59D", "moyen": "#FFC94D", "bas": "#FF6B6B"}

DOSSIER = os.path.dirname(os.path.abspath(services.__file__))
FICHIER_HISTO = os.path.join(DOSSIER, "donnees", "historique.json")

# ----------------------------------------------------------------------------- historique

def lire_histo():
    try:
        with open(FICHIER_HISTO, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def ecrire_histo(h):
    os.makedirs(os.path.dirname(FICHIER_HISTO), exist_ok=True)
    with open(FICHIER_HISTO, "w", encoding="utf-8") as f:
        json.dump(h, f, ensure_ascii=False, indent=1)


def enregistrer(choix, origine, mise):
    h = lire_histo()
    h.insert(0, {"id": uuid.uuid4().hex[:8], "cree": datetime.now().strftime("%d/%m/%Y %H:%M"),
                 "origine": origine, "mise": mise,
                 "matchs": [{"div": c["match"]["div"], "date": c["match"]["date"].isoformat(),
                             "heure": c["match"]["heure"], "dom": c["match"]["dom"], "ext": c["match"]["ext"],
                             "marche": c["code"], "cote": c["cote"], "p": round(c["p"], 3)} for c in choix]})
    ecrire_histo(h)


def statut_combine(combi):
    etats = []
    for m in combi["matchs"]:
        r = resultat(m["div"], date.fromisoformat(m["date"]), m["dom"], m["ext"])
        etats.append(None if r is None else (r, M.gagne(m.get("marche", "O25"), *r)))
    if any(e and not e[1] for e in etats):
        return "perdu", etats
    if all(e for e in etats):
        return "gagne", etats
    return "attente", etats


# ----------------------------------------------------------------------------- affichage

def pastilles(forme_eq):
    return "".join(f'<i class="{r["resultat"]}">{r["resultat"]}</i>' for r in reversed(forme_eq[:5]))


def barre_1x2(p):
    a, b, c = p["1"], p["X"], p["2"]
    return (f'<div class="bar3"><div style="width:{a*100:.0f}%;background:#2EE59D">1 · {a:.0%}</div>'
            f'<div style="width:{b*100:.0f}%;background:#8FA3B8">X · {b:.0%}</div>'
            f'<div style="width:{c*100:.0f}%;background:#FFC94D">2 · {c:.0%}</div></div>')


def carte_pari(sel, num=None):
    m = sel["match"]
    hist = historique_ligue(m["div"])
    f_d, f_e = ap.forme(hist, m["dom"]), ap.forme(hist, m["ext"])
    tete = f"{num}. " if num else ""
    est = "" if sel["reelle"] else "<span class='est'>estimée</span>"
    st.markdown(f"""<div class="carte">
<div class="haut"><span>{tete}{ap.jour(m['date'])} · {ap.heure_locale(m['date'], m['heure'])} GMT</span>
<span class="badge">{esc(ligue(m['div'], False))}</span></div>
<div class="corps"><div class="anneau" style="--p:{sel['p']*100:.0f};--c:{COUL[niveau(sel['p'])]}"><span>{sel['p']:.0%}</span></div>
<div class="equipes">{esc(m['dom'])}<span class="f">{pastilles(f_d)}</span><br>{esc(m['ext'])}<span class="f">{pastilles(f_e)}</span></div>
<div class="cote"><small>cote</small><b>{sel['cote']:.2f}</b>{est}</div></div>
<div class="pari">{esc(nom_pari(sel['code']))}</div>
<div class="details"><span>Buts attendus <b>{m['buts_attendus']:.1f}</b></span>
<span>Score probable <b>{m['scores'][0][1]}</b></span><span>1 / X / 2 <b>{m['p']['1']:.0%} / {m['p']['X']:.0%} / {m['p']['2']:.0%}</b></span></div></div>""",
                unsafe_allow_html=True)
    with st.expander("Fiche du match et tous les pronostics"):
        fiche_match(m, hist, f_d, f_e)


def fiche_match(m, hist, f_d, f_e):
    st.markdown(barre_1x2(m["p"]), unsafe_allow_html=True)
    tot, scores = ap.distribution_buts(m["lam_dom"], m["lam_ext"])
    df = pd.DataFrame({"Buts": [str(k) for k in range(7)] + ["7+"], "Proba": tot})
    graph = alt.Chart(df).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4, color="#2EE59D").encode(
        x=alt.X("Buts:N", sort=None, title="Total de buts dans le match"),
        y=alt.Y("Proba:Q", axis=alt.Axis(format="%"), title=None),
        tooltip=[alt.Tooltip("Buts:N"), alt.Tooltip("Proba:Q", format=".0%")]).properties(height=180)
    st.altair_chart(graph, width="stretch")
    st.caption("Scores les plus probables : " + " · ".join(f"{s} ({p:.0%})" for p, s in scores)
               + f"  |  Buts attendus : {esc(m['dom'])} {m['lam_dom']:.1f}, {esc(m['ext'])} {m['lam_ext']:.1f}")
    st.markdown("**Tous les pronostics**")
    lignes = []
    for c, mk in M.MARCHES.items():
        cote, reelle = m["cotes"][c]
        lignes.append({"Type": mk["famille"], "Pari": mk["nom"], "Proba": round(100 * m["p"][c]),
                       "Cote juste": round(1 / m["p"][c], 2), "Cote": cote,
                       "Source cote": "bookmakers" if reelle else "estimée"})
    st.dataframe(pd.DataFrame(lignes), hide_index=True, width="stretch", height=320,
                 column_config={"Proba": st.column_config.ProgressColumn("Proba %", min_value=0, max_value=100, format="%d%%"),
                                "Cote juste": st.column_config.NumberColumn(format="%.2f", help="1 / proba : en dessous de cette cote, le pari ne vaut pas le coup"),
                                "Cote": st.column_config.NumberColumn(format="%.2f")})
    g, d = st.columns(2)
    for col, eq, fo in ((g, m["dom"], f_d), (d, m["ext"], f_e)):
        with col:
            st.markdown(f"**{esc(eq)}** : derniers matchs")
            if fo:
                st.dataframe(pd.DataFrame([{"Date": r["date"].strftime("%d/%m"), "": r["lieu"],
                                            "Adversaire": r["adversaire"], "Score": r["score"]} for r in fo]),
                             hide_index=True, width="stretch")
    h2h = ap.confrontations(hist, m["dom"], m["ext"])
    st.markdown("**Confrontations directes** (3 dernières saisons)")
    if h2h:
        st.dataframe(pd.DataFrame([{"Date": r["date"].strftime("%d/%m/%Y"), "Match": r["match"]} for r in h2h]),
                     hide_index=True, width="stretch")
    else:
        st.caption("Aucune confrontation récente dans ce championnat.")


def ticket(choix, mise, cle_bouton, origine):
    t = M.totaux(choix)
    gain = mise * t["cote_totale"]
    estimees = sum(1 for c in choix if not c["reelle"])
    note = (f" {estimees} cote(s) estimée(s) : vérifie-les chez ton bookmaker." if estimees else "")
    st.markdown(f"""<div class="ticket"><div class="l">
<div><small>Matchs</small><b>{len(choix)}</b></div><div><small>Cote totale</small><b>{t['cote_totale']:.2f}</b></div>
<div><small>Chance que tout passe</small><b>{t['proba_totale']:.0%}</b></div>
<div><small>Gain si gagné ({f_cfa(mise)})</small><b>{f_cfa(gain)}</b></div></div>
<div class="warn">Environ {max(1, round(1 / t['proba_totale']))} tickets de ce type pour un gagnant en moyenne.{esc(note)}
Mise seulement ce que tu peux te permettre de perdre.</div></div>""", unsafe_allow_html=True)
    if st.button("Enregistrer ce combiné dans Mes combinés", key=cle_bouton, width="stretch"):
        enregistrer(choix, origine, mise)
        st.toast("Combiné enregistré. Les résultats seront vérifiés automatiquement.")


# ----------------------------------------------------------------------------- page

with st.expander("Réglages"):
    c1, c2 = st.columns(2)
    top = c2.slider("Championnats retenus (les plus prolifiques)", 3, 22, 12)
    p_min = c1.slider("Proba minimale par match", 0.50, 0.90, 0.60, 0.01, format="%.2f")
    cote_min = c2.slider("Cote minimale par match", 1.05, 2.50, 1.20, 0.05, format="%.2f")
    mise = c1.number_input("Mise par combiné (F CFA)", 100, 1_000_000, 1000, 100)
    max_ligue = c2.slider("Matchs max d'un même championnat", 1, 5, 2)

# Période des matchs : date et heure de début (heure GMT d'Abidjan)
maintenant = datetime.utcnow().replace(second=0, microsecond=0)
with st.expander("Période des matchs (date et heure de coup d'envoi)", expanded=False):
    d1, h1 = st.columns(2)
    deb_date = d1.date_input("À partir du", maintenant.date(), min_value=maintenant.date(),
                             max_value=maintenant.date() + timedelta(days=10), format="DD/MM/YYYY")
    deb_heure = h1.time_input("à partir de", time(0, 0) if deb_date > maintenant.date() else maintenant.time(),
                              step=900, key=f"deb_h_{deb_date}")
    d2, h2 = st.columns(2)
    fin_date = d2.date_input("Jusqu'au", max(deb_date, maintenant.date() + timedelta(days=3)),
                             min_value=deb_date, max_value=maintenant.date() + timedelta(days=10), format="DD/MM/YYYY")
    fin_heure = h2.time_input("jusqu'à", time(23, 59), step=900)
    st.caption("Heures GMT (heure d'Abidjan). Seuls les matchs qui commencent dans cette période sont pris en compte.")
debut_periode = datetime.combine(deb_date, deb_heure)
fin_periode = datetime.combine(fin_date, fin_heure)
if fin_periode <= debut_periode:
    st.error("La fin de la période doit être après le début.")
jours = max(1, (fin_date - maintenant.date()).days + 1)

with st.spinner("Vérification de mes pronostics passés et analyse des matchs à venir..."):
    top_divs = tuple(r["div"] for r in classement(ap.code_saison())[:top])
    C = critique(top_divs)
    A = analyse(top, jours, json.dumps(C["reglages"], sort_keys=True))
matchs = [m for m in A["matchs"] if debut_periode <= ap.coup_envoi_local(m["date"], m["heure"]) <= fin_periode]
st.markdown(f"""<div class="hero"><h1>Agent parieur</h1>
<p>Pronostics sur {len(M.MARCHES)} types de paris et combinés sur mesure, qui s'améliorent en vérifiant leurs erreurs.</p>
<div class="kpis"><div><b>{len(matchs)}</b>matchs analysés</div><div><b>{len(A['top'])}</b>championnats</div>
<div><b>{C['n']}</b>matchs revérifiés</div><div><b>{debut_periode:%d/%m %H:%M} → {fin_periode:%d/%m %H:%M}</b>période (GMT)</div></div></div>""",
            unsafe_allow_html=True)

t_matchs, t_combi, t_prono, t_res, t_auto, t_mes, t_ligues = st.tabs(
    ["Matchs", "Combiné", "Pronostics", "Résultats", "Autocritique", "Mes combinés", "Championnats"])

LEGENDE = ("<div class='legende'><span><i style='background:#2EE59D'></i>Confiance forte (75 % et +)</span>"
           "<span><i style='background:#FFC94D'></i>Moyenne (60 à 74 %)</span>"
           "<span><i style='background:#FF6B6B'></i>Faible (moins de 60 %)</span></div>")


def ligne_match(m, mp, score=None, ok=None):
    """Une ligne de match compacte : heure, équipes, pari conseillé, confiance et cote."""
    n = niveau(mp["p"])
    if score:
        sd, se = score
        eqs = (f"<div>{esc(m['dom'])}<span class='sc'>{sd}</span></div>"
               f"<div>{esc(m['ext'])}<span class='sc'>{se}</span></div>")
        haut = f"{m['date']:%d/%m}<small>terminé</small>"
    else:
        eqs = f"<div>{esc(m['dom'])}</div><div>{esc(m['ext'])}</div>"
        haut = f"{ap.heure_locale(m['date'], m['heure'])}<small>GMT</small>"
    res = "" if ok is None else f"<span class='res {'ok' if ok else 'ko'}'>{'✓' if ok else '✗'}</span>"
    return (f"<div class='lm' style='--c:{COUL[n]}'><div class='h'>{haut}</div><div class='eq'>{eqs}</div>"
            f"<div class='pr'><b>{esc(nom_pari(mp['code']))}</b><span class='conf {n}'>{mp['p']:.0%}</span>"
            f"<span class='mini-cote'>{mp['cote']:.2f}</span>{res}</div></div>")


# --- Matchs du jour, par championnat
with t_matchs:
    if not matchs:
        st.warning("Aucun match ne commence dans cette période dans ces championnats. Le calendrier est mis à jour "
                   "le mardi et le vendredi : élargis la période des matchs plus haut.")
    else:
        jours_m = sorted({m["date"] for m in matchs})
        j_sel = st.segmented_control("Jour", jours_m, default=jours_m[0], format_func=ap.jour,
                                     label_visibility="collapsed", key="jour_matchs") or jours_m[0]
        g1, g2 = st.columns([2, 1])
        lig_m = g1.multiselect("Championnats", sorted({m["div"] for m in matchs}, key=lambda d: A["top"].index(d)),
                               format_func=ligue, placeholder="Tous les championnats", label_visibility="collapsed")
        tri = g2.selectbox("Tri", ["Par championnat", "Plus sûrs d'abord"], label_visibility="collapsed")
        du_jour = [m for m in matchs if m["date"] == j_sel and (not lig_m or m["div"] in lig_m)]
        avec = [(m, M.meilleur_pari(m, 1.25, C.get("fiabilite"))) for m in du_jour]
        avec = [(m, mp) for m, mp in avec if mp]
        st.markdown(LEGENDE, unsafe_allow_html=True)
        if not avec:
            st.info("Aucun match ce jour-là pour ces championnats.")
        elif tri == "Plus sûrs d'abord":
            st.markdown("".join(ligne_match(m, mp) for m, mp in sorted(avec, key=lambda x: -x[1]["p"])),
                        unsafe_allow_html=True)
        else:
            for div in sorted({m["div"] for m, _ in avec}, key=lambda d: A["top"].index(d)):
                lot = [(m, mp) for m, mp in avec if m["div"] == div]
                st.markdown(f"<div class='ligue-tete'>{esc(ligue(div, False))}<span>{len(lot)}</span></div>"
                            + "".join(ligne_match(m, mp) for m, mp in lot), unsafe_allow_html=True)
        if avec:
            with st.expander("Ouvrir la fiche complète d'un match"):
                choix_f = st.selectbox("Match", range(len(avec)), key="fiche_sel",
                                       format_func=lambda i: f"{avec[i][0]['dom']} – {avec[i][0]['ext']}")
                mf = avec[choix_f][0]
                hist_f = historique_ligue(mf["div"])
                fiche_match(mf, hist_f, ap.forme(hist_f, mf["dom"]), ap.forme(hist_f, mf["ext"]))

# --- Résultats : ce que j'avais conseillé sur les matchs récents, vérifié
with t_res:
    R = recents(top_divs, json.dumps(C["reglages"], sort_keys=True), json.dumps(C.get("fiabilite", {}), sort_keys=True))
    if not R:
        st.info("Pas encore de matchs joués à vérifier dans ces championnats.")
    else:
        ok = sum(r["ok"] for r in R)
        forts = [r for r in R if niveau(r["p"]) == "haut"]
        ok_f = sum(r["ok"] for r in forts)
        st.markdown(f"""<div class='perf'><div><b>{ok}/{len(R)}</b>conseils gagnants</div>
<div><b>{ok / len(R):.0%}</b>taux de réussite</div>
<div><b>{(f"{ok_f / len(forts):.0%}" if forts else "–")}</b>en confiance forte ({len(forts)})</div>
<div><b>{R[-1]['date']:%d/%m} → {R[0]['date']:%d/%m}</b>période</div></div>""", unsafe_allow_html=True)
        st.caption("Pour chaque match des 7 derniers jours de données, le pari que j'aurais conseillé, calculé seulement "
                   "avec les matchs joués avant, puis vérifié sur le vrai score.")
        filtre = st.segmented_control("Afficher", ["Tous", "Gagnés", "Perdus"], default="Tous",
                                      label_visibility="collapsed", key="res_filtre") or "Tous"
        vus = [r for r in R if filtre == "Tous" or (r["ok"] if filtre == "Gagnés" else not r["ok"])]
        for div in sorted({r["div"] for r in vus}, key=lambda d: A["top"].index(d) if d in A["top"] else 99):
            lot = [r for r in vus if r["div"] == div]
            st.markdown(f"<div class='ligue-tete'>{esc(ligue(div, False))}<span>{sum(r['ok'] for r in lot)}/{len(lot)}</span></div>"
                        + "".join(ligne_match(r, r, (r["bd"], r["be"]), r["ok"]) for r in lot), unsafe_allow_html=True)

OPTIONS_PARIS = [M.MEILLEUR] + list(M.MARCHES)


def lib_option(code):
    if code == M.MEILLEUR:
        return "Meilleur pari de chaque match (tous types)"
    return f"{M.MARCHES[code]['famille']} · {M.MARCHES[code]['nom']}"


# --- Combiné sur mesure
with t_combi:
    if not matchs:
        st.warning("Aucun match ne commence dans cette période dans ces championnats. Le calendrier des matchs est "
                   "mis à jour le mardi et le vendredi : élargis la période (date et heure) en haut de la page.")
    else:
        k1, k2 = st.columns([3, 1])
        marche = k1.selectbox("Type de pari", OPTIONS_PARIS, index=OPTIONS_PARIS.index("O25"), format_func=lib_option)
        taille = k2.number_input("Nombre de matchs", 1, 15, 5)
        strat = st.segmented_control("Stratégie", ["securite", "equilibre", "valeur"], default="securite",
                                     format_func={"securite": "Sécurité", "equilibre": "Équilibré", "valeur": "Valeur"}.get) or "securite"
        st.caption({"securite": "Les paris les plus probables.",
                    "equilibre": "Bonne probabilité avec des cotes plus intéressantes (1,40 minimum).",
                    "valeur": "Là où ma probabilité dépasse le plus celle des bookmakers (paris avec vraies cotes uniquement)."}[strat])
        fiab = C.get("fiabilite", {})
        if marche != M.MEILLEUR and fiab.get(marche) is not None and fiab[marche] < 0:
            st.warning("D'après mon autocritique, ce type de pari est un de mes points faibles en ce moment. "
                       "Regarde l'onglet Autocritique avant de miser.")
        cle_ex = f"{marche}|{strat}"
        exclus = st.session_state.setdefault("exclus", {}).setdefault(cle_ex, [])
        b1, b2 = st.columns(2)
        if b2.button("Autre combiné", width="stretch", help="Écarte les matchs déjà proposés"):
            exclus += st.session_state.get(f"dernier_{cle_ex}", [])
        if b1.button("Revenir au meilleur", width="stretch"):
            exclus.clear()
        S = M.selectionner(matchs, marche, int(taille), strat, p_min, cote_min, exclus, max_ligue, fiab)
        choix = S["choix"]
        st.session_state[f"dernier_{cle_ex}"] = [(c["match"]["dom"], c["match"]["ext"]) for c in choix]
        if not choix:
            st.warning("Aucun match ne passe les filtres pour ce pari. Baisse la proba minimale ou la cote minimale, "
                       "ou élargis la période des matchs.")
        else:
            if len(choix) < taille:
                st.info(f"Seulement {len(choix)} match(s) passent les filtres pour ce pari.")
            ticket(choix, mise, f"save_{cle_ex}", f"{nom_pari(marche)} · {strat}")
            for i, c in enumerate(choix, 1):
                carte_pari(c, i)
            if S["remplacants"]:
                with st.expander("Remplaçants"):
                    for c in S["remplacants"]:
                        m = c["match"]
                        st.write(f"{m['dom']} – {m['ext']} · {nom_pari(c['code'])} · {ligue(m['div'])} · "
                                 f"{ap.jour(m['date'])} · cote {c['cote']:.2f} · proba {c['p']:.0%}")

# --- Pronostics de tous les matchs + constructeur
with t_prono:
    st.write("Le pronostic complet de chaque match. Coche des matchs et choisis le pari pour composer ton propre combiné.")
    f1, f2 = st.columns(2)
    ligues_dispo = sorted({m["div"] for m in matchs}, key=lambda d: A["top"].index(d))
    sel_ligues = f1.multiselect("Championnats", ligues_dispo, format_func=ligue, placeholder="Tous")
    jours_dispo = sorted({m["date"] for m in matchs})
    sel_jours = f2.multiselect("Jours", jours_dispo, format_func=ap.jour, placeholder="Tous")
    vue = [m for m in matchs if (not sel_ligues or m["div"] in sel_ligues) and (not sel_jours or m["date"] in sel_jours)]
    noms = {M.MARCHES[c]["nom"]: c for c in M.MARCHES}
    if vue:
        lignes = []
        for m in vue:
            mp = M.meilleur_pari(m, 1.25, C.get("fiabilite"))
            lignes.append({"Ajouter": False, "Match": f"{m['dom']} – {m['ext']}", "Ligue": ligue(m["div"]),
                           "Jour": f"{ap.jour(m['date'])} {ap.heure_locale(m['date'], m['heure'])}",
                           "1": round(100 * m["p"]["1"]), "X": round(100 * m["p"]["X"]), "2": round(100 * m["p"]["2"]),
                           "+2,5": round(100 * m["p"]["O25"]), "LDM": round(100 * m["p"]["BTTS"]),
                           "Score": m["scores"][0][1],
                           "Pari": M.MARCHES[mp["code"]]["nom"] if mp else M.MARCHES["1X"]["nom"],
                           "Conseil %": round(100 * mp["p"]) if mp else None, "_k": cle_match(m)})
        df = pd.DataFrame(lignes)
        ed = st.data_editor(df, hide_index=True, width="stretch", height=430, key="editeur",
                            column_order=["Ajouter", "Match", "Pari", "Conseil %", "1", "X", "2", "+2,5", "LDM", "Score", "Ligue", "Jour"],
                            disabled=["Match", "Ligue", "Jour", "1", "X", "2", "+2,5", "LDM", "Score", "Conseil %"],
                            column_config={"Pari": st.column_config.SelectboxColumn("Pari (modifiable)", options=list(noms), width="medium"),
                                           "1": st.column_config.NumberColumn("1 %"), "X": st.column_config.NumberColumn("X %"),
                                           "2": st.column_config.NumberColumn("2 %"), "+2,5": st.column_config.NumberColumn("+2,5 %"),
                                           "LDM": st.column_config.NumberColumn("LDM %", help="Les deux équipes marquent"),
                                           "Conseil %": st.column_config.NumberColumn("Proba du pari %")})
        st.caption("Pari : mon conseil pour chaque match (modifiable). LDM = les deux équipes marquent.")
        par_cle = {cle_match(m): m for m in vue}
        perso = []
        for _, row in ed[ed["Ajouter"]].iterrows():
            m = par_cle.get(row["_k"]); code = noms.get(row["Pari"])
            if m and code:
                cote, reelle = m["cotes"][code]
                perso.append({"match": m, "code": code, "p": m["p"][code], "cote": cote, "reelle": reelle, "valeur": None})
        if perso:
            st.subheader("Ton combiné")
            ticket(perso, mise, "save_perso", "Perso")
            for c in perso:
                st.write(f"{c['match']['dom']} – {c['match']['ext']} : {nom_pari(c['code'])} · proba {c['p']:.0%} · "
                         f"cote {c['cote']:.2f}{'' if c['reelle'] else ' (estimée)'}")
    else:
        st.info("Aucun match pour ces filtres.")

# --- Autocritique
with t_auto:
    st.markdown("<div class='carte'><b>Ce que j'ai appris de mes erreurs</b><ul style='margin:6px 0 0;padding-left:18px'>"
                + "".join(f"<li>{esc(l)}</li>" for l in C["lecons"]) + "</ul></div>", unsafe_allow_html=True)
    if C.get("marches"):
        k1, k2, k3 = st.columns(3)
        k1.metric("Matchs revérifiés", C["n"])
        k2.metric("Pronostics vérifiés", f"{C['n'] * len(M.MARCHES):,}".replace(",", " "))
        k3.metric("Erreur réduite", f"{C['gain_test']:.1%}", help="Mesuré sur les matchs les plus récents, avec des "
                  "réglages appris uniquement sur les matchs plus anciens.")
        st.subheader("Fiabilité de chaque type de pari")
        fam = st.pills("Type", M.FAMILLES, selection_mode="multi", default=None)
        lignes = [l for l in C["marches"] if not fam or l["famille"] in fam]
        st.dataframe(pd.DataFrame([{
            "Pari": l["nom"], "Type": l["famille"],
            "Annoncé %": round(100 * l["annonce"]), "Réel %": round(100 * l["reel"]),
            "Fois à 60 %+": l["choix"],
            "Réussite à 60 %+": round(100 * l["reussite"]) if l["reussite"] is not None else None,
            "Corrigé": "oui" if l["corrige"] else "", "Gain récent": f"{100 * l['gain_test']:+.1f} %"} for l in lignes]),
            hide_index=True, width="stretch", height=420,
            column_config={"Réussite à 60 %+": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%d%%")})
        st.caption("Annoncé / Réel : probabilité moyenne que j'annonçais et fréquence réelle. Réussite à 60 %+ : quand "
                   "je donnais ce pari à 60 % ou plus, combien de fois il est passé. Corrigé : j'ai recalibré mes "
                   "probabilités pour ce pari.")
        dfc = pd.DataFrame([{"Pari": l["nom"], "Réussite": 100 * l["reussite"], "Fois": l["choix"]}
                            for l in C["marches"] if l["reussite"] is not None and l["choix"] >= 15])
        if not dfc.empty:
            ch = alt.Chart(dfc).mark_bar(cornerRadiusEnd=4).encode(
                y=alt.Y("Pari:N", sort="-x", title=None), x=alt.X("Réussite:Q", title="Réussite quand annoncé à 60 %+ (%)",
                                                                  scale=alt.Scale(domain=[0, 100])),
                color=alt.condition("datum.Réussite >= 60", alt.value("#2EE59D"), alt.value("#FF6B6B")),
                tooltip=["Pari", alt.Tooltip("Réussite:Q", format=".0f"), "Fois"]).properties(height=22 * len(dfc))
            regle = alt.Chart(pd.DataFrame({"x": [60]})).mark_rule(strokeDash=[4, 4], color="#E6EDF3").encode(x="x")
            st.altair_chart(ch + regle, width="stretch")
            st.caption("En rouge : les paris qui passent moins souvent que ce que j'annonçais. Je les évite en mode « meilleur pari ».")
        r = C["reglages"]
        with st.expander("Comment j'apprends"):
            st.write("À chaque ouverture (et toutes les 3 heures), je rejoue tous les matchs déjà joués de la saison. "
                     "Pour chacun, je refais le pronostic que j'aurais donné avant le coup d'envoi, pour tous les types de "
                     "paris, puis je le compare au vrai score. Je garde les réglages qui se sont le moins trompés, je "
                     "corrige le nombre de buts de chaque championnat et je recalibre chaque type de pari. Pour ne pas "
                     "me mentir, j'apprends sur les matchs les plus anciens et je me juge sur les plus récents.")
            st.caption(f"Réglages actuels : poids des bookmakers {r['poids']['1x2']:.0%} (1X2) et {r['poids']['o25']:.0%} "
                       f"(buts), saison passée {r['poids_prec']:.0%}, lissage {r['prior']:.0f} matchs, "
                       f"{len(r['calibration'])} paris recalibrés.")

# --- Mes combinés
with t_mes:
    h = lire_histo()
    if not h:
        st.info("Aucun combiné enregistré. Utilise le bouton « Enregistrer » sous un combiné.")
    else:
        bilan, lignes = 0.0, []
        for combi in h:
            stt, etats = statut_combine(combi)
            cote_t = 1.0
            for m in combi["matchs"]:
                cote_t *= m["cote"]
            if stt == "gagne":
                bilan += combi["mise"] * (cote_t - 1)
            elif stt == "perdu":
                bilan -= combi["mise"]
            lignes.append((combi, stt, etats, cote_t))
        n_g = sum(1 for l in lignes if l[1] == "gagne"); n_p = sum(1 for l in lignes if l[1] == "perdu")
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Combinés", len(h)); k2.metric("Gagnés", n_g); k3.metric("Perdus", n_p)
        k4.metric("Bilan", f_cfa(bilan))
        lib = {"gagne": "Gagné", "perdu": "Perdu", "attente": "En attente"}
        for combi, stt, etats, cote_t in lignes:
            with st.container(border=True):
                st.markdown(f"<span class='statut {stt}'>{lib[stt]}</span> &nbsp; **{esc(combi['origine'])}** · "
                            f"{esc(combi['cree'])} · cote {cote_t:.2f} · mise {f_cfa(combi['mise'])}",
                            unsafe_allow_html=True)
                for m, e in zip(combi["matchs"], etats):
                    etat = ("à venir ou résultat pas encore publié" if e is None
                            else f"{e[0][0]}-{e[0][1]} " + ("✅" if e[1] else "❌"))
                    st.write(f"{m['dom']} – {m['ext']} · {nom_pari(m.get('marche', 'O25'))} "
                             f"(cote {m['cote']:.2f}) : {etat}")
                if st.button("Supprimer", key=f"del_{combi['id']}"):
                    ecrire_histo([x for x in lire_histo() if x["id"] != combi["id"]])
                    st.rerun()
        st.caption("Les résultats sont publiés deux fois par semaine par la source de données. L'historique est gardé "
                   "sur le serveur, qui peut être réinitialisé lors d'une mise à jour : télécharge une sauvegarde de temps en temps.")
    s1, s2 = st.columns(2)
    s1.download_button("Télécharger une sauvegarde", json.dumps(h, ensure_ascii=False, indent=1),
                       "mes_combines.json", "application/json", width="stretch", disabled=not h)
    fichier = s2.file_uploader("Restaurer une sauvegarde", type="json", label_visibility="collapsed")
    if fichier is not None and st.session_state.get("restaure") != fichier.file_id:
        try:
            donnees = json.load(fichier)
            ids = {x["id"] for x in lire_histo()}
            ecrire_histo(lire_histo() + [x for x in donnees if x.get("id") not in ids])
            st.session_state.restaure = fichier.file_id
            st.rerun()
        except Exception:
            st.error("Fichier de sauvegarde illisible.")


# --- Championnats
with t_ligues:
    saison = ap.code_saison()
    cl = classement(saison)
    if not cl:
        st.warning("Données indisponibles pour le moment.")
    else:
        st.subheader(f"Où marque-t-on le plus ? Saison {saison[:2]}/{saison[2:]}")
        dfl = pd.DataFrame([{"Championnat": ligue(r["div"]), "Pays": r["nom"].split(" - ")[0],
                             "Buts/match": round(r["buts_match"], 2), "% +2,5": round(100 * r["over25"]),
                             "% les deux marquent": round(100 * r["btts"]), "Matchs": r["n"],
                             "Retenu": r["div"] in A["top"]} for r in cl])
        bar = alt.Chart(dfl).mark_bar(cornerRadiusEnd=4).encode(
            y=alt.Y("Championnat:N", sort="-x", title=None),
            x=alt.X("% +2,5:Q", title="% de matchs avec 3 buts ou plus"),
            color=alt.condition("datum.Retenu", alt.value("#2EE59D"), alt.value("#5B6E84")),
            tooltip=["Championnat", "Pays", "Buts/match", "% +2,5", "% les deux marquent", "Matchs"]
        ).properties(height=26 * len(dfl))
        st.altair_chart(bar, width="stretch")
        st.caption("En vert : les championnats utilisés pour les combinés (réglable dans Réglages).")
        st.dataframe(dfl.drop(columns="Retenu"), hide_index=True, width="stretch")
        st.subheader("Équipes d'un championnat")
        div = st.selectbox("Championnat", [r["div"] for r in cl], format_func=lambda d: ap.CHAMPIONNATS[d])
        eq = equipes(div)
        if eq:
            st.dataframe(pd.DataFrame(eq), hide_index=True, width="stretch",
                         column_config={"% +2,5": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%d%%")})

import theme
theme.bandeau_18()
st.caption("Données : football-data.co.uk, mises à jour deux fois par semaine. Heures en GMT (Abidjan). Cotes réelles "
           "pour 1X2 et plus/moins de 2,5 buts ; les autres sont estimées à partir de mes probabilités. Outil d'analyse, "
           "aucune garantie de gain. Paris réservés aux majeurs, dans le respect de la loi de ton pays.")

