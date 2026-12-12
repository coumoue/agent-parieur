"""Briques d'affichage partagées par les pages : lignes de match, fiche de match, taux de fiabilité."""
import json
from urllib.parse import quote

import altair as alt
import pandas as pd
import streamlit as st

from services import ap, M, recents, f_cfa, critique, analyse, classement, historique_ligue, esc, ligue, nom_pari
from theme import niveau
import config_app as CFG

COUL = {"haut": "#2EE59D", "moyen": "#FFC94D", "bas": "#FF6B6B"}

LEGENDE = ("<div class='legende'><span><i style='background:#2EE59D'></i>Confiance forte (75 % et +)</span>"
           "<span><i style='background:#FFC94D'></i>Moyenne (60 à 74 %)</span>"
           "<span><i style='background:#FF6B6B'></i>Faible (moins de 60 %)</span>"
           "<span>🛡 Fiabilité = taux de réussite réel de ce type de pari, vérifié sur les vrais scores</span></div>")

# Catégories de pronostics (comme dans les applis du genre) : nom -> codes de paris possibles
CATEGORIES = {
    "Meilleur pari": None,
    "Victoire domicile": ["1"],
    "Match nul": ["X"],
    "Victoire extérieur": ["2"],
    "Double chance": ["1X", "X2", "12"],
    "Plus de 1,5 but": ["O15"],
    "Plus de 2,5 buts": ["O25"],
    "Moins de 3,5 buts": ["U35"],
    "Les deux marquent": ["BTTS"],
    "Score exact": "SCORE",
}


# ----------------------------------------------------------------------------- données communes

def contexte(top=None, jours=10):
    """Autocritique + analyse des matchs à venir (en cache), matchs pas encore commencés."""
    top = ap.TOUS if top is None else top  # tous les championnats : des tickets chaque jour
    top_divs = tuple(ap.divs_suivis(classement(ap.code_saison()), top))
    C = critique(top_divs)
    A = analyse(top, jours, json.dumps(C["reglages"], sort_keys=True))
    matchs = [m for m in A["matchs"] if not ap.deja_commence(m)]
    return C, A, matchs, top_divs


def fiabilites(C):
    """Taux de fiabilité de chaque type de pari : % de réussite réel quand l'appli le conseillait
    (proba annoncée de 60 % ou plus), mesuré par l'autocritique sur les matchs déjà joués."""
    return {l["code"]: l["reussite"] for l in C.get("marches", [])
            if l.get("reussite") is not None and l.get("choix", 0) >= 15}


def pari_categorie(m, cat, C):
    """Le pari d'un match pour une catégorie donnée (dict code, p, cote, reelle) ou None."""
    codes = CATEGORIES[cat]
    if codes is None:
        return M.meilleur_pari(m, 1.25, C.get("fiabilite"))
    if codes == "SCORE":
        p, s = m["scores"][0]
        return {"code": "SCORE", "p": p, "cote": round(0.93 / p, 2) if p else None, "reelle": False, "score": s}
    best = max(codes, key=lambda c: m["p"][c])
    cote, reelle = m["cotes"][best]
    return {"code": best, "p": m["p"][best], "cote": cote, "reelle": reelle}


def libelle(mp):
    return f"Score exact {mp['score']}" if mp["code"] == "SCORE" else nom_pari(mp["code"])


# ----------------------------------------------------------------------------- affichage

def badge_fiab(code, fiab):
    f = fiab.get(code)
    if f is None:
        return ""
    return f"<span class='fiab' title='Taux de réussite réel de ce type de pari'>🛡 {f:.0%}</span>"


def _go_m(m):
    """Attribut de clic d'un match : ouvre sa fiche (statistiques, compositions...) sans recharger la page."""
    if not (m.get("div") and m.get("date")):
        return ""
    v = "|".join(["p", m["div"], m["date"].isoformat(), m["dom"], m["ext"]])
    return ' data-go="' + esc(v) + '"'


def nom_eq(m, cote):
    """Nom d'équipe cliquable (ouvre la fiche de l'équipe)."""
    if not m.get("div"):
        return esc(m[cote])
    v = "|".join(["q", m["div"], m[cote]])
    return "<span class='eq-go' data-go=\"" + esc(v) + "\">" + esc(m[cote]) + "</span>"


def ligne_match(m, mp, fiab=None, score=None, ok=None, verrou=False):
    """Une ligne de match : heure, équipes, pari conseillé, confiance, fiabilité et cote.
    Toucher la ligne ouvre la fiche du match, toucher un nom d'équipe ouvre la fiche de l'équipe."""
    fiab = fiab or {}
    if verrou:
        return (f"<div class='lm' style='--c:#5B6E84'{_go_m(m)}><div class='h'>{ap.heure_locale(m['date'], m['heure'])}<small>GMT</small></div>"
                f"<div class='eq'><div>{nom_eq(m, 'dom')}</div><div>{nom_eq(m, 'ext')}</div></div>"
                f"<div class='pr'><b>🔒 Pronostic Premium</b><span class='prem'>PREMIUM</span></div></div>")
    n = niveau(mp["p"]) if mp["code"] != "SCORE" else "moyen"
    if score:
        sd, se = score
        eqs = (f"<div>{nom_eq(m, 'dom')}<span class='sc'>{sd}</span></div>"
               f"<div>{nom_eq(m, 'ext')}<span class='sc'>{se}</span></div>")
        haut = f"{m['date']:%d/%m}<small>terminé</small>"
    else:
        eqs = f"<div>{nom_eq(m, 'dom')}</div><div>{nom_eq(m, 'ext')}</div>"
        haut = f"{ap.heure_locale(m['date'], m['heure'])}<small>GMT</small>"
    res = "" if ok is None else f"<span class='res {'ok' if ok else 'ko'}'>{'✓' if ok else '✗'}</span>"
    cote = f"<span class='mini-cote'>{mp['cote']:.2f}</span>" if mp.get("cote") else ""
    return (f"<div class='lm' style='--c:{COUL[n]}'{_go_m(m)}><div class='h'>{haut}</div><div class='eq'>{eqs}</div>"
            f"<div class='pr'><b>{esc(libelle(mp))}</b><span class='conf {n}'>{mp['p']:.0%}</span>"
            f"{badge_fiab(mp['code'], fiab)}{cote}{res}</div></div>")


def liste_par_ligue(paires, ordre, fiab, verrous=None):
    """Affiche des (match, pari) groupés par championnat."""
    verrous = verrous or set()
    for div in sorted({m["div"] for m, _ in paires}, key=lambda d: ordre.index(d) if d in ordre else 99):
        lot = [(m, mp) for m, mp in paires if m["div"] == div]
        st.markdown(f"<div class='ligue-tete'>{esc(ligue(div, False))}<span>{len(lot)}</span></div>"
                    + "".join(ligne_match(m, mp, fiab, verrou=id(m) in verrous) for m, mp in lot), unsafe_allow_html=True)


def gratuits_du_jour(matchs, n=3):
    """Les matchs dont le pronostic est offert en mode gratuit : les n premiers de chaque jour."""
    ok = set()
    for d in {m["date"] for m in matchs}:
        for m in sorted((x for x in matchs if x["date"] == d), key=lambda x: x["heure"])[:n]:
            ok.add(id(m))
    return ok


def pastilles(forme_eq):
    return "".join(f'<i class="{r["resultat"]}">{r["resultat"]}</i>' for r in reversed(forme_eq[:5]))


def barre_1x2(p):
    a, b, c = p["1"], p["X"], p["2"]
    return (f'<div class="bar3"><div style="width:{a*100:.0f}%;background:#2EE59D">1 · {a:.0%}</div>'
            f'<div style="width:{b*100:.0f}%;background:#8FA3B8">X · {b:.0%}</div>'
            f'<div style="width:{c*100:.0f}%;background:#FFC94D">2 · {c:.0%}</div></div>')


def fiche_match(m, hist, f_d, f_e, fiab=None):
    fiab = fiab or {}
    st.markdown(barre_1x2(m["p"]), unsafe_allow_html=True)
    tot, scores = ap.distribution_buts(m["lam_dom"], m["lam_ext"])
    df = pd.DataFrame({"Buts": [str(k) for k in range(7)] + ["7+"], "Proba": tot})
    graph = alt.Chart(df).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4, color="#2EE59D").encode(
        x=alt.X("Buts:N", sort=None, title="Total de buts dans le match"),
        y=alt.Y("Proba:Q", axis=alt.Axis(format="%"), title=None),
        tooltip=[alt.Tooltip("Buts:N"), alt.Tooltip("Proba:Q", format=".0%")]).properties(height=180)
    st.altair_chart(graph, width="stretch")
    st.caption("Scores exacts les plus probables : " + " · ".join(f"{s} ({p:.0%})" for p, s in scores)
               + f"  |  Buts attendus : {m['dom']} {m['lam_dom']:.1f}, {m['ext']} {m['lam_ext']:.1f}")
    st.markdown("**Tous les pronostics du match**")
    lignes = []
    for c, mk in M.MARCHES.items():
        cote, reelle = m["cotes"][c]
        f = fiab.get(c)
        lignes.append({"Type": mk["famille"], "Pari": mk["nom"], "Proba": round(100 * m["p"][c]),
                       "Fiabilité": round(100 * f) if f is not None else None,
                       "Cote juste": round(1 / m["p"][c], 2), "Cote": cote,
                       "Source cote": "bookmakers" if reelle else "estimée"})
    st.dataframe(pd.DataFrame(lignes), hide_index=True, width="stretch", height=320,
                 column_config={"Proba": st.column_config.ProgressColumn("Proba %", min_value=0, max_value=100, format="%d%%"),
                                "Fiabilité": st.column_config.NumberColumn("Fiabilité %", format="%d%%",
                                    help="Taux de réussite réel de ce type de pari quand je le conseille"),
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


@st.dialog("Fiche du match", width="large")
def dialogue_match(m, fiab):
    hist = historique_ligue(m["div"])
    f_d, f_e = ap.forme(hist, m["dom"]), ap.forme(hist, m["ext"])
    st.markdown(f"<div class='carte'><div class='haut'><span>{ap.jour(m['date'])} · "
                f"{ap.heure_locale(m['date'], m['heure'])} GMT</span><span class='badge'>{esc(ligue(m['div'], False))}</span></div>"
                f"<div class='equipes' style='margin-top:8px'>{esc(m['dom'])}<span class='f'>{pastilles(f_d)}</span><br>"
                f"{esc(m['ext'])}<span class='f'>{pastilles(f_e)}</span></div></div>", unsafe_allow_html=True)
    mp = M.meilleur_pari(m, 1.25, None)
    if mp:
        st.markdown(ligne_match(m, mp, fiab), unsafe_allow_html=True)
    fiche_match(m, hist, f_d, f_e, fiab)


def selecteur_fiche(paires, fiab, cle):
    """Choisir un match de la liste et ouvrir sa fiche."""
    if not paires:
        return
    a, b = st.columns([3, 1], vertical_alignment="bottom")
    i = a.selectbox("Fiche d'un match", range(len(paires)), key=f"sel_{cle}",
                    format_func=lambda i: f"{paires[i][0]['dom']} – {paires[i][0]['ext']} ({ligue(paires[i][0]['div'])})")
    if b.button("Ouvrir", key=f"btn_{cle}", width="stretch", type="primary"):
        dialogue_match(paires[i][0], fiab)


# ----------------------------------------------------------------------------- historique des tickets

def recents_contexte(C, top_divs, jours=7):
    """Pronostics des matchs joués des derniers jours (même calcul que la page Résultats)."""
    return recents(top_divs, json.dumps(C["reglages"], sort_keys=True),
                   json.dumps(C.get("fiabilite", {}), sort_keys=True), jours)


def historique_tickets(R, C, fiab, cle):
    """Tickets et combinés proposés chaque jour joué, gagnés ou perdus (pages Résultats et Tickets)."""
    T = M.historique_tickets(R, fiab, C.get("fiabilite"))
    if not T:
        st.info("Pas assez de matchs joués sur la période pour recomposer les tickets.")
        return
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
<div><b>{min(t['date'] for t in T):%d/%m} → {max(t['date'] for t in T):%d/%m}</b>période</div></div>""", unsafe_allow_html=True)
    st.dataframe(pd.DataFrame(lignes), hide_index=True, width="stretch",
                 column_config={"Réussite": st.column_config.ProgressColumn("Réussite %", min_value=0, max_value=100, format="%d%%")})
    a, b = st.columns(2)
    f_t = a.segmented_control("Afficher", ["Tous", "Gagnés", "Perdus"], default="Tous",
                              label_visibility="collapsed", key=f"{cle}_filtre_t") or "Tous"
    choix_t = b.multiselect("Tickets", types, placeholder="Tous les tickets", label_visibility="collapsed",
                            key=f"{cle}_types_t")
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
                st.markdown("".join(ligne_match(m, o, fiab, (m["bd"], m["be"]), o["ok"]) for m, o in t["jambes"]),
                            unsafe_allow_html=True)
                st.caption(f"{len(t['jambes'])} match(s) · chance annoncée que tout passe : {t['p']:.0%} · "
                           f"1 000 F misés → {f_cfa(1000 * t['cote']) if t['ok'] else '0 F'}")
    st.caption("Pour chaque jour joué : le pronostic gratuit, le pari du jour, les trois tickets prêts à jouer "
               "et le combiné +2,5 buts sur 5 matchs que l'appli composait, avec les mêmes règles que la page "
               "Tickets et seulement les matchs joués avant. Les cotes sont celles des bookmakers quand elles "
               "existent, sinon estimées. Les performances passées ne garantissent pas les futures.")


# ----------------------------------------------------------------------------- parier chez un bookmaker
# Où trouver chaque pari chez le bookmaker (libellés usuels de Betclic et 1xBet).
_RUBRIQUE = {
    "1": "Résultat du match (1X2) → 1", "X": "Résultat du match (1X2) → X", "2": "Résultat du match (1X2) → 2",
    "1X": "Double chance → 1X", "X2": "Double chance → X2", "12": "Double chance → 12",
    "BTTS": "Les deux équipes marquent → Oui", "NBTTS": "Les deux équipes marquent → Non",
    "D05": "Total buts domicile → Plus de 0.5", "D15": "Total buts domicile → Plus de 1.5",
    "E05": "Total buts extérieur → Plus de 0.5", "E15": "Total buts extérieur → Plus de 1.5",
    "HD-15": "Handicap → Domicile -1.5", "HE-15": "Handicap → Extérieur -1.5",
    "HD+15": "Handicap → Domicile +1.5", "HE+15": "Handicap → Extérieur +1.5",
    "1&O15": "Résultat + total buts → 1 et Plus de 1.5", "2&O15": "Résultat + total buts → 2 et Plus de 1.5",
    "1X&O15": "Double chance + total buts → 1X et Plus de 1.5",
    "X2&O15": "Double chance + total buts → X2 et Plus de 1.5",
    "BTTS&O25": "Les deux marquent + total buts → Oui et Plus de 2.5",
}
for _n in ("0.5", "1.5", "2.5", "3.5", "4.5"):
    _k = _n.replace(".", "")
    _RUBRIQUE[f"O{_k}"] = f"Total buts → Plus de {_n}"
    _RUBRIQUE[f"U{_k}"] = f"Total buts → Moins de {_n}"


def rubrique_bookmaker(code):
    return _RUBRIQUE.get(code, nom_pari(code))


def _lien(nom, defaut):
    try:
        return st.secrets.get(nom, defaut) or defaut
    except Exception:
        return defaut


def texte_ticket(choix, mise=None, code_1xbet=""):
    """Récapitulatif à recopier chez le bookmaker (ou à partager) : un bloc par match."""
    t = M.totaux(choix)
    tete = f"COMBINÉ {len(choix)} MATCHS" if len(choix) > 1 else "PARI SIMPLE"
    lignes = [f"{tete} · cote totale {t['cote_totale']:.2f}", ""]
    for i, c in enumerate(choix, 1):
        m = c["match"]
        lignes += [f"{i}. {m['dom']} - {m['ext']}",
                   f"   {ligue(m['div'], False)} · {ap.jour(m['date'])} {ap.heure_locale(m['date'], m['heure'])} GMT",
                   f"   Pari : {nom_pari(c['code'])}",
                   f"   Où le trouver : {rubrique_bookmaker(c['code'])}",
                   f"   Cote : {c['cote']:.2f}" + ("" if c["reelle"] else " (estimée, à vérifier)"), ""]
    if mise:
        lignes.append(f"Mise {f_cfa(mise)} → gain possible {f_cfa(mise * t['cote_totale'])}")
    if code_1xbet:
        lignes.append(f"Code coupon 1xBet : {code_1xbet}")
    return "\n".join(lignes).strip()


def bloc_bookmakers(choix, mise, cle):
    """Option « Parier sur Betclic / 1xBet » : récapitulatif copiable, liens et code coupon 1xBet."""
    if not choix:
        return
    with st.expander("🎟 Parier sur Betclic ou 1xBet (code et récapitulatif)"):
        st.caption("Betclic et 1xBet ne permettent pas à une autre appli de remplir ton ticket à ta place : "
                   "il n'existe pas d'accès officiel pour ça. Voici le plus rapide : le récapitulatif ci-dessous "
                   "(bouton copier en haut à droite) indique pour chaque match le pari et la rubrique où le trouver.")
        texte = texte_ticket(choix, mise, st.session_state.get(f"code1x_{cle}", "").strip())
        st.code(texte, language=None)
        c1, c2 = st.columns(2)
        c1.link_button("Ouvrir Betclic", _lien("LIEN_BETCLIC", CFG.LIEN_BETCLIC), width="stretch")
        c2.link_button("Ouvrir 1xBet", _lien("LIEN_1XBET", CFG.LIEN_1XBET), width="stretch")
        st.markdown("**Obtenir un code de pari 1xBet** (à partager ou à rejouer) :\n"
                    "1. Ajoute les matchs ci-dessus dans ton coupon 1xBet.\n"
                    "2. Dans le coupon, touche **Enregistrer / Sauvegarder le coupon** : 1xBet donne un code.\n"
                    "3. Colle ce code ici : il s'ajoute au récapitulatif et au partage WhatsApp. "
                    "Toute personne peut le charger avec **Charger le coupon** dans 1xBet.")
        st.text_input("Code coupon 1xBet (facultatif)", key=f"code1x_{cle}", placeholder="ex. 7XK2P")
        st.caption("Betclic n'a pas de code à charger : il faut ajouter les matchs un par un "
                   "(la recherche par nom d'équipe va vite). Vérifie toujours les cotes, elles bougent.")
        st.link_button("Partager sur WhatsApp", "https://wa.me/?text=" + quote(texte), width="stretch")

