"""Agent parieur : application web de combinés « Plus de 2,5 buts ».
Lancer en local :  streamlit run app.py   (fonctionne sur téléphone et PC)."""
import json
import os
import uuid
from datetime import date, datetime

import altair as alt
import pandas as pd
import streamlit as st

import importlib

import agent_parieur as ap

# Recharge le moteur à chaque exécution : après une mise à jour du code sur le serveur,
# l'ancienne version resterait sinon en mémoire.
ap = importlib.reload(ap)
ap.CACHE_HEURES = 3
DOSSIER = os.path.dirname(os.path.abspath(__file__))
FICHIER_HISTO = os.path.join(DOSSIER, "donnees", "historique.json")

st.set_page_config(page_title="Agent parieur", page_icon="⚽", layout="centered",
                   initial_sidebar_state="collapsed")

st.markdown("""
<style>
.block-container{padding-top:1rem;max-width:820px}
.hero{background:linear-gradient(135deg,#0B6B3A 0%,#0B8F4D 55%,#16A35C 100%);color:#fff;
  border-radius:18px;padding:20px 22px;margin-bottom:14px;position:relative;overflow:hidden}
.hero:after{content:"";position:absolute;right:-60px;top:-60px;width:220px;height:220px;border-radius:50%;
  border:2px solid rgba(255,255,255,.18)}
.hero:before{content:"";position:absolute;right:50px;top:0;bottom:0;border-left:2px solid rgba(255,255,255,.14)}
.hero h1{color:#fff;font-size:1.9rem;margin:0 0 4px;padding:0;line-height:1.1}
.hero p{margin:0;opacity:.9;font-size:.95rem}
.hero .kpis{display:flex;gap:22px;flex-wrap:wrap;margin-top:14px}
.hero .kpis div{font-size:.78rem;opacity:.85}.hero .kpis b{display:block;font-size:1.35rem;opacity:1}
.carte{background:#fff;border:1px solid #DCE6DC;border-radius:16px;padding:14px 16px;margin:10px 0 4px;
  box-shadow:0 1px 2px rgba(16,40,26,.05)}
.carte .haut{display:flex;justify-content:space-between;gap:10px;align-items:center;font-size:.8rem;color:#4B6355}
.badge{background:#E6F4EC;color:#0B6B3A;border-radius:999px;padding:2px 10px;font-weight:600;white-space:nowrap}
.carte .corps{display:flex;align-items:center;gap:14px;margin-top:8px}
.anneau{flex:none;width:62px;height:62px;border-radius:50%;display:grid;place-items:center;
  background:conic-gradient(#0B8F4D calc(var(--p)*1%),#E3EAE3 0)}
.anneau span{width:48px;height:48px;border-radius:50%;background:#fff;display:grid;place-items:center;
  font-weight:800;font-size:.95rem;color:#12241A}
.equipes{flex:1;font-weight:700;font-size:1.02rem;line-height:1.35;color:#12241A}
.equipes .f{display:inline-flex;gap:3px;margin-left:6px;vertical-align:middle}
.f i{width:16px;height:16px;border-radius:4px;font-size:10px;font-style:normal;color:#fff;display:inline-grid;place-items:center}
.f .V{background:#16A35C}.f .N{background:#9AA89F}.f .D{background:#D9534F}
.cote{flex:none;text-align:center;background:#12241A;color:#fff;border-radius:12px;padding:6px 12px}
.cote small{display:block;font-size:.65rem;opacity:.75}.cote b{font-size:1.15rem}
.details{display:flex;gap:16px;flex-wrap:wrap;margin-top:8px;font-size:.82rem;color:#4B6355}
.details b{color:#12241A}
.ticket{background:#12241A;color:#fff;border-radius:16px;padding:16px 18px;margin:8px 0}
.ticket .l{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}
.ticket small{opacity:.7;display:block;font-size:.75rem}.ticket b{font-size:1.4rem}
.ticket .warn{font-size:.78rem;opacity:.75;margin-top:8px}
.statut{border-radius:999px;padding:2px 10px;font-size:.78rem;font-weight:700}
.gagne{background:#DDF3E6;color:#0B6B3A}.perdu{background:#F8DEDD;color:#A3302C}.attente{background:#ECEFEA;color:#4B6355}
@media(max-width:600px){.hero h1{font-size:1.5rem}.carte .corps{gap:10px}.anneau{width:54px;height:54px}
 .anneau span{width:42px;height:42px;font-size:.85rem}.equipes{font-size:.95rem}}
</style>
""", unsafe_allow_html=True)


# ----------------------------------------------------------------------------- données (en cache)

@st.cache_data(ttl=3 * 3600, show_spinner=False)
def critique(divs):
    return ap.autocritique(list(divs))


@st.cache_data(ttl=3 * 3600, show_spinner=False)
def analyse(top, jours, params, corrections):
    return ap.analyser_matchs(top, jours, dict(params), dict(corrections))


@st.cache_data(ttl=3 * 3600, show_spinner=False)
def historique_ligue(div):
    return ap.matchs_ligue(div)


@st.cache_data(ttl=3 * 3600, show_spinner=False)
def classement(saison):
    return ap.stats_championnats(saison)


@st.cache_data(ttl=3 * 3600, show_spinner=False)
def equipes(div):
    return ap.stats_equipes(div)


@st.cache_data(ttl=3 * 3600, show_spinner=False)
def resultat(div, d, dom, ext):
    return ap.resultat_match(div, d, dom, ext)


def esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def ligue(div, court=True):
    nom = ap.CHAMPIONNATS[div]
    return nom.split(" - ")[1] if court else nom


def f_cfa(x):
    return f"{x:,.0f} F".replace(",", " ")


def cle(c):
    return f"{c['div']}|{c['date']}|{c['dom']}|{c['ext']}"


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
                 "matchs": [{"div": c["div"], "date": c["date"].isoformat(), "heure": c["heure"],
                             "dom": c["dom"], "ext": c["ext"], "cote": c["cote_over"], "p": round(c["p"], 3)}
                            for c in choix]})
    ecrire_histo(h)


def statut_combine(combi):
    etats = []
    for m in combi["matchs"]:
        r = resultat(m["div"], date.fromisoformat(m["date"]), m["dom"], m["ext"])
        etats.append(None if r is None else (r, sum(r) >= 3))
    if any(e and not e[1] for e in etats):
        return "perdu", etats
    if all(e for e in etats):
        return "gagne", etats
    return "attente", etats


# ----------------------------------------------------------------------------- affichage d'un match

def pastilles(forme_eq):
    return "".join(f'<i class="{r["resultat"]}">{r["resultat"]}</i>' for r in reversed(forme_eq[:5]))


def carte_match(c, num=None):
    hist = historique_ligue(c["div"])
    f_d, f_e = ap.forme(hist, c["dom"]), ap.forme(hist, c["ext"])
    pm = f"{c['p_marche']:.0%}" if c["p_marche"] is not None else "–"
    tete = f"{num}. " if num else ""
    od = f"{c['over_dom']:.0%}" if c["over_dom"] is not None else "–"
    oe = f"{c['over_ext']:.0%}" if c["over_ext"] is not None else "–"
    cote = f"{c['cote_over']:.2f}" if c["cote_over"] else "–"
    st.markdown(f"""<div class="carte">
<div class="haut"><span>{tete}{ap.jour(c['date'])} · {ap.heure_locale(c['date'], c['heure'])} GMT</span>
<span class="badge">{esc(ligue(c['div'], False))}</span></div>
<div class="corps"><div class="anneau" style="--p:{c['p']*100:.0f}"><span>{c['p']:.0%}</span></div>
<div class="equipes">{esc(c['dom'])}<span class="f">{pastilles(f_d)}</span><br>{esc(c['ext'])}<span class="f">{pastilles(f_e)}</span></div>
<div class="cote"><small>+2,5</small><b>{cote}</b></div></div>
<div class="details"><span>Buts attendus <b>{c['buts_attendus']:.1f}</b></span><span>Modèle <b>{c['p_modele']:.0%}</b></span>
<span>Bookmakers <b>{pm}</b></span><span>+2,5 cette saison <b>{od}</b> / <b>{oe}</b></span></div></div>""",
                unsafe_allow_html=True)
    with st.expander("Fiche du match"):
        fiche_match(c, hist, f_d, f_e)


def fiche_match(c, hist, f_d, f_e):
    tot, scores = ap.distribution_buts(c["lam_dom"], c["lam_ext"])
    df = pd.DataFrame({"Buts": [str(k) for k in range(7)] + ["7+"], "Proba": tot})
    df["Zone"] = ["2 buts ou moins" if i < 3 else "3 buts ou plus" for i in range(8)]
    graph = alt.Chart(df).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
        x=alt.X("Buts:N", sort=None, title="Total de buts dans le match"),
        y=alt.Y("Proba:Q", axis=alt.Axis(format="%"), title=None),
        color=alt.Color("Zone:N", scale=alt.Scale(domain=["2 buts ou moins", "3 buts ou plus"],
                                                  range=["#B9C6BD", "#0B8F4D"]), legend=alt.Legend(orient="top", title=None)),
        tooltip=[alt.Tooltip("Buts:N"), alt.Tooltip("Proba:Q", format=".0%")]).properties(height=200)
    st.altair_chart(graph, width="stretch")
    st.caption("Scores les plus probables : " + " · ".join(f"{s} ({p:.0%})" for p, s in scores)
               + f"  |  Buts attendus : {esc(c['dom'])} {c['lam_dom']:.1f}, {esc(c['ext'])} {c['lam_ext']:.1f}")
    g, d = st.columns(2)
    for col, eq, fo in ((g, c["dom"], f_d), (d, c["ext"], f_e)):
        with col:
            st.markdown(f"**{esc(eq)}** : derniers matchs")
            if fo:
                st.dataframe(pd.DataFrame([{"Date": r["date"].strftime("%d/%m"), "": r["lieu"],
                                            "Adversaire": r["adversaire"], "Score": r["score"],
                                            "+2,5": "oui" if r["total"] >= 3 else "non"} for r in fo]),
                             hide_index=True, width="stretch")
                n_over = sum(r["total"] >= 3 for r in fo)
                st.caption(f"{n_over} matchs sur {len(fo)} avec 3 buts ou plus")
    h2h = ap.confrontations(hist, c["dom"], c["ext"])
    st.markdown("**Confrontations directes** (3 dernières saisons)")
    if h2h:
        st.dataframe(pd.DataFrame([{"Date": r["date"].strftime("%d/%m/%Y"), "Match": r["match"],
                                    "+2,5": "oui" if r["total"] >= 3 else "non"} for r in h2h]),
                     hide_index=True, width="stretch")
    else:
        st.caption("Aucune confrontation récente dans ce championnat.")


def ticket(choix, mise, cle_bouton, origine):
    t = ap.totaux(choix)
    gain = mise * t["cote_totale"]
    esper = t["proba_totale"] * gain - mise
    st.markdown(f"""<div class="ticket"><div class="l">
<div><small>Matchs</small><b>{len(choix)}</b></div><div><small>Cote totale</small><b>{t['cote_totale']:.2f}</b></div>
<div><small>Chance que tout passe</small><b>{t['proba_totale']:.0%}</b></div>
<div><small>Gain si gagné ({f_cfa(mise)} misés)</small><b>{f_cfa(gain)}</b></div></div>
<div class="warn">Espérance selon le modèle : {'+' if esper >= 0 else ''}{f_cfa(esper)} par ticket. Environ {max(1, round(1 / t['proba_totale']))} tickets
de ce type pour un gagnant en moyenne. Mise seulement ce que tu peux te permettre de perdre.</div></div>""",
                unsafe_allow_html=True)
    if st.button("Enregistrer ce combiné dans Mes combinés", key=cle_bouton, width="stretch"):
        enregistrer(choix, origine, mise)
        st.toast("Combiné enregistré. Les résultats seront vérifiés automatiquement.")


# ----------------------------------------------------------------------------- page

with st.expander("Réglages"):
    c1, c2 = st.columns(2)
    taille = c1.slider("Matchs dans le combiné", 2, 8, 5)
    jours = c2.slider("Horizon (jours)", 1, 7, 3)
    top = c1.slider("Championnats retenus (les plus prolifiques)", 3, 22, 10)
    p_min = c2.slider("Proba minimale par match", 0.50, 0.80, 0.60, 0.01, format="%.2f")
    cote_min = c1.slider("Cote minimale par match", 1.10, 2.00, 1.30, 0.05, format="%.2f")
    mise = c2.number_input("Mise par combiné (F CFA)", 100, 1_000_000, 1000, 100)

with st.spinner("Vérification de mes prédictions passées et analyse des matchs à venir..."):
    top_divs = tuple(r["div"] for r in classement(ap.code_saison())[:top])
    C = critique(top_divs)
    A = analyse(top, jours, tuple(sorted(C["params"].items())), tuple(sorted(C["corrections"].items())))
cands = A["candidats"]
nb_ok = sum(1 for c in cands if c["p"] >= p_min and c["cote_over"])
st.markdown(f"""<div class="hero"><h1>Agent parieur</h1>
<p>Combinés « Plus de 2,5 buts » dans les championnats où l'on marque le plus.</p>
<div class="kpis"><div><b>{len(cands)}</b>matchs analysés</div><div><b>{nb_ok}</b>au-dessus de {p_min:.0%}</div>
<div><b>{len(A['top'])}</b>championnats</div><div><b>{C['n']}</b>prédictions revérifiées</div></div></div>""",
            unsafe_allow_html=True)

t_combi, t_auto, t_tous, t_mes, t_ligues = st.tabs(
    ["Combinés", "Autocritique", "Tous les matchs", "Mes combinés", "Championnats"])

# --- Combinés proposés
with t_combi:
    if not A["nb_calendrier"]:
        st.warning(f"Aucun match à venir d'ici {jours} jours dans ces championnats. Le calendrier est mis à "
                   "jour le mardi et le vendredi : allonge l'horizon dans Réglages.")
    else:
        strat = st.segmented_control("Stratégie", list(ap.STRATEGIES), default="securite",
                                     format_func=lambda k: ap.STRATEGIES[k].split(" : ")[0]) or "securite"
        st.caption(ap.STRATEGIES[strat])
        if "exclus" not in st.session_state:
            st.session_state.exclus = {}
        exclus = st.session_state.exclus.setdefault(strat, [])
        b1, b2 = st.columns(2)
        if b2.button("Autre combiné", width="stretch", help="Écarte les matchs déjà proposés"):
            exclus += st.session_state.get(f"dernier_{strat}", [])
        if b1.button("Revenir au meilleur", width="stretch"):
            exclus.clear()
        S = ap.selectionner(cands, taille, strat, p_min, cote_min, exclus)
        choix = S["choix"]
        st.session_state[f"dernier_{strat}"] = [(c["dom"], c["ext"]) for c in choix]
        if not choix:
            st.warning("Aucun match ne passe les filtres. Baisse la proba minimale ou allonge l'horizon.")
        else:
            if len(choix) < taille:
                st.info(f"Seulement {len(choix)} match(s) passent les filtres.")
            ticket(choix, mise, f"save_{strat}", ap.STRATEGIES[strat].split(" : ")[0])
            for i, c in enumerate(choix, 1):
                carte_match(c, i)
            if S["remplacants"]:
                with st.expander("Remplaçants"):
                    for c in S["remplacants"]:
                        st.write(f"{c['dom']} – {c['ext']} · {ligue(c['div'])} · {ap.jour(c['date'])} · "
                                 f"cote {c['cote_over']:.2f} · proba {c['p']:.0%}")

# --- Tous les matchs + constructeur
with t_tous:
    st.write("Tous les matchs analysés. Coche ceux que tu veux pour composer ton propre combiné.")
    f1, f2 = st.columns(2)
    ligues_dispo = sorted({c["div"] for c in cands}, key=lambda d: A["top"].index(d))
    sel_ligues = f1.multiselect("Championnats", ligues_dispo, format_func=ligue, placeholder="Tous")
    jours_dispo = sorted({c["date"] for c in cands})
    sel_jours = f2.multiselect("Jours", jours_dispo, format_func=ap.jour, placeholder="Tous")
    vue = [c for c in cands if (not sel_ligues or c["div"] in sel_ligues) and (not sel_jours or c["date"] in sel_jours)]
    vue.sort(key=lambda c: c["p"], reverse=True)
    if vue:
        df = pd.DataFrame([{"Ajouter": False, "Match": f"{c['dom']} – {c['ext']}", "Ligue": ligue(c["div"]),
                            "Jour": f"{ap.jour(c['date'])} {ap.heure_locale(c['date'], c['heure'])}",
                            "Proba": round(100 * c["p"]), "Cote": c["cote_over"],
                            "Buts att.": round(c["buts_attendus"], 1), "_k": cle(c)} for c in vue])
        ed = st.data_editor(df, hide_index=True, width="stretch", height=420,
                            column_order=["Ajouter", "Match", "Proba", "Cote", "Ligue", "Jour", "Buts att."],
                            disabled=["Match", "Ligue", "Jour", "Proba", "Cote", "Buts att."],
                            column_config={"Proba": st.column_config.ProgressColumn("Proba %", min_value=0, max_value=100, format="%d%%"),
                                           "Cote": st.column_config.NumberColumn(format="%.2f")},
                            key="editeur")
        cles = set(ed.loc[ed["Ajouter"], "_k"])
        perso = [c for c in vue if cle(c) in cles and c["cote_over"]]
        if perso:
            st.subheader("Ton combiné")
            ticket(perso, mise, "save_perso", "Perso")
    else:
        st.info("Aucun match pour ces filtres.")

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
                    if e is None:
                        etat = "à venir ou résultat pas encore publié"
                    else:
                        etat = f"{e[0][0]}-{e[0][1]} " + ("✅" if e[1] else "❌")
                    st.write(f"{esc(m['dom'])} – {esc(m['ext'])} ({ligue(m['div'])}, cote {m['cote']:.2f}) : {etat}")
                if st.button("Supprimer", key=f"del_{combi['id']}"):
                    ecrire_histo([x for x in lire_histo() if x["id"] != combi["id"]])
                    st.rerun()
        st.caption("Les résultats sont publiés deux fois par semaine par la source de données. "
                   "L'historique est gardé sur le serveur, qui peut être réinitialisé lors d'une mise à jour : "
                   "télécharge une sauvegarde de temps en temps.")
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
            color=alt.condition("datum.Retenu", alt.value("#0B8F4D"), alt.value("#B9C6BD")),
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

# --- Autocritique
with t_auto:
    st.markdown("<div class='carte'><b>Ce que j'ai appris de mes erreurs</b><ul style='margin:6px 0 0;padding-left:18px'>"
                + "".join(f"<li>{esc(l)}</li>" for l in C["lecons"]) + "</ul></div>", unsafe_allow_html=True)
    if C.get("ligues"):
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Prédictions revérifiées", C["n"])
        k2.metric("Erreur réduite", f"{C['gain_test']:.1%}", help="Mesuré sur les matchs les plus récents, "
                  "avec des réglages appris uniquement sur les matchs plus anciens.")
        if C["reussite"] is not None:
            k3.metric("Choix Sécurité réussis", f"{C['reussite']:.0%}")
        if C["combis"]:
            k4.metric("Combinés de 5 gagnés", f"{sum(1 for _, ok, _ in C['combis'] if ok)}/{len(C['combis'])}")
        st.subheader("Mes probabilités tombent-elles juste ?")
        dc = pd.DataFrame([{"Annoncé": t + 5, "Réel": round(100 * x), "Matchs": n, "Version": v}
                           for v, cal in (("Avant correction", C["calibration_avant"]), ("Après correction", C["calibration_apres"]))
                           for t, n, x in cal])
        diag = alt.Chart(pd.DataFrame({"x": [20, 95], "y": [20, 95]})).mark_line(strokeDash=[4, 4], color="#9AA89F").encode(x="x", y="y")
        pts = alt.Chart(dc).mark_line(point=True).encode(
            x=alt.X("Annoncé:Q", title="Proba annoncée (%)", scale=alt.Scale(domain=[20, 95])),
            y=alt.Y("Réel:Q", title="% réel de +2,5", scale=alt.Scale(domain=[20, 95])),
            color=alt.Color("Version:N", scale=alt.Scale(domain=["Avant correction", "Après correction"],
                                                        range=["#B9C6BD", "#0B8F4D"]), legend=alt.Legend(orient="top", title=None)),
            tooltip=["Version", "Annoncé", "Réel", "Matchs"])
        st.altair_chart(diag + pts, width="stretch")
        st.caption("Plus la courbe verte suit la diagonale, plus mes probabilités sont honnêtes.")
        st.subheader("Par championnat")
        st.dataframe(pd.DataFrame([{"Championnat": ligue(l["div"]), "Matchs": l["n"],
                                    "Annoncé %": round(100 * l["annonce"]), "Réel %": round(100 * l["reel"]),
                                    "Correction": f"{100 * l['correction']:+.0f} pts",
                                    "Mes choix réussis": f"{l['reussite_choix']:.0%} ({l['choix']})" if l["choix"] else "–"}
                                   for l in C["ligues"]]), hide_index=True, width="stretch")
        st.subheader("Mes derniers choix vérifiés")
        st.dataframe(pd.DataFrame([{"Date": r["date"].strftime("%d/%m"), "Match": f"{r['dom']} – {r['ext']}",
                                    "Ligue": ligue(r["div"]), "Proba": f"{r['p']:.0%}",
                                    "Cote": r["cote"], "Score": r["score"], "+2,5": "✅" if r["y"] else "❌"}
                                   for r in C["choix_recents"]]), hide_index=True, width="stretch",
                     column_config={"Cote": st.column_config.NumberColumn(format="%.2f")})
        p = C["params"]
        with st.expander("Comment j'apprends"):
            st.write(
                "À chaque ouverture (et toutes les 3 heures), je rejoue tous les matchs déjà joués de la saison : "
                "pour chacun, je refais la prédiction que j'aurais faite avant le coup d'envoi, puis je la compare au "
                "vrai score. J'essaie plusieurs réglages et je garde ceux qui se sont le moins trompés. Je corrige "
                "aussi chaque championnat où je surestime ou sous-estime les buts. Pour vérifier que je ne me "
                "raconte pas d'histoires, j'apprends sur les matchs les plus anciens et je me juge sur les plus récents.")
            st.caption(f"Réglages actuels : poids des bookmakers {p['poids_marche']:.0%}, poids de la saison passée "
                       f"{p['poids_prec']:.0%}, lissage {p['prior']:.0f} matchs.")

st.divider()
st.caption("Données : football-data.co.uk, mises à jour deux fois par semaine. Heures en GMT (Abidjan). "
           "Outil d'analyse, aucune garantie de gain. Paris réservés aux majeurs, dans le respect de la loi de ton pays.")
