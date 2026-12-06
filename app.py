"""Application web : combinés « Plus de 2,5 buts ».
Lancer en local :  streamlit run app.py
Fonctionne sur téléphone et PC (mise en page adaptée aux petits écrans)."""
import streamlit as st

import agent_parieur as ap

st.set_page_config(page_title="Agent parieur", page_icon="⚽", layout="centered",
                   initial_sidebar_state="collapsed")

st.markdown("""
<style>
.block-container{padding-top:1.2rem;max-width:760px}
.match{border:1px solid rgba(128,128,128,.25);border-radius:14px;padding:12px 14px;margin-bottom:10px}
.match .equipes{font-size:1.05rem;font-weight:700;line-height:1.3}
.match .infos{font-size:.85rem;opacity:.75}
.match .chiffres{display:flex;gap:18px;flex-wrap:wrap;margin-top:6px;font-size:.95rem}
.match .chiffres b{font-size:1.15rem}
.barre{height:6px;border-radius:3px;background:rgba(128,128,128,.2);margin-top:8px}
.barre>div{height:6px;border-radius:3px;background:#1f9d55}
</style>
""", unsafe_allow_html=True)

CACHE = 3 * 3600


@st.cache_data(ttl=CACHE, show_spinner=False)
def championnats(saison):
    return ap.stats_championnats(saison)


@st.cache_data(ttl=CACHE, show_spinner=False)
def combine(top, jours, taille, p_min, cote_min, exclure):
    return ap.proposer_combine(top, jours, taille, p_min, cote_min, exclure)


@st.cache_data(ttl=24 * 3600, show_spinner=False)
def fiabilite(top, p_min, cote_min):
    return ap.backtest(top, p_min, cote_min)


def nom_court(div):
    return ap.CHAMPIONNATS[div].split(" - ")[1]


def esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


st.title("⚽ Agent parieur")
st.caption("Combinés « Plus de 2,5 buts » dans les championnats où l'on marque le plus.")

with st.expander("Réglages"):
    c1, c2 = st.columns(2)
    taille = c1.slider("Matchs dans le combiné", 2, 8, 5)
    jours = c2.slider("Horizon (jours)", 1, 7, 3)
    top = c1.slider("Championnats retenus (les plus prolifiques)", 3, 22, 10)
    p_min = c2.slider("Proba minimale par match", 0.50, 0.80, 0.60, 0.01, format="%.2f")
    cote_min = c1.slider("Cote minimale par match", 1.10, 2.00, 1.30, 0.05, format="%.2f")

if "exclus" not in st.session_state:
    st.session_state.exclus = []

onglet_combi, onglet_ligues, onglet_fiab = st.tabs(["Combiné", "Championnats", "Fiabilité"])

with onglet_combi:
    b1, b2 = st.columns(2)
    if b1.button("Proposer un combiné", type="primary", width="stretch"):
        st.session_state.exclus = []
        st.session_state.demande = True
    autre = b2.button("Autre combiné", width="stretch",
                      help="Écarte les matchs déjà proposés et en choisit d'autres")
    if autre and st.session_state.get("dernier"):
        st.session_state.exclus += st.session_state.dernier
        st.session_state.demande = True

    if st.session_state.get("demande"):
        with st.spinner("Analyse des championnats et des matchs à venir..."):
            r = combine(top, jours, taille, p_min, cote_min, tuple(st.session_state.exclus))
        st.caption("Championnats analysés : " + ", ".join(nom_court(d) for d in r["top"]))
        choix = r["choix"]
        st.session_state.dernier = [(c["dom"], c["ext"]) for c in choix]
        if not r["nb_calendrier"]:
            st.warning(f"Aucun match trouvé dans ces championnats d'ici {jours} jours. "
                       "Le calendrier est mis à jour le mardi et le vendredi : essaie un horizon plus long.")
        elif not choix:
            st.warning("Aucun match ne passe les filtres. Baisse la proba minimale ou allonge l'horizon dans Réglages.")
        else:
            if len(choix) < taille:
                st.info(f"Seulement {len(choix)} match(s) passent les filtres.")
            m1, m2, m3 = st.columns(3)
            m1.metric("Cote totale", f"{r['cote_totale']:.2f}")
            m2.metric("Chance que tout passe", f"{r['proba_totale']:.0%}")
            m3.metric("Gain pour 1 000 F", f"{1000 * r['cote_totale']:,.0f} F".replace(",", " "))
            for c in choix:
                pm = f"{c['p_marche']:.0%}" if c["p_marche"] is not None else "-"
                st.markdown(f"""<div class="match">
<div class="equipes">{esc(c['dom'])} – {esc(c['ext'])}</div>
<div class="infos">{ap.jour(c['date'])} {esc(c['heure'])} · {esc(ap.CHAMPIONNATS[c['div']])}</div>
<div class="chiffres"><span>Cote <b>{c['cote_over']:.2f}</b></span><span>Proba <b>{c['p']:.0%}</b></span>
<span>Buts attendus <b>{c['buts_attendus']:.1f}</b></span></div>
<div class="infos">Modèle {c['p_modele']:.0%} · bookmakers {pm} · +2,5 cette saison :
{esc(c['dom'])} {c['over_dom']:.0%}, {esc(c['ext'])} {c['over_ext']:.0%}</div>
<div class="barre"><div style="width:{c['p']*100:.0f}%"></div></div></div>""", unsafe_allow_html=True)
            if r["remplacants"]:
                with st.expander("Remplaçants"):
                    for c in r["remplacants"]:
                        st.write(f"{c['dom']} – {c['ext']} · {nom_court(c['div'])} · {ap.jour(c['date'])} · "
                                 f"cote {c['cote_over']:.2f} · proba {c['p']:.0%}")
            st.caption(f"Même à 70 % par match, un combiné de 5 ne passe qu'environ 1 fois sur 6. "
                       f"Mise seulement ce que tu peux te permettre de perdre.")
    else:
        st.info("Appuie sur « Proposer un combiné » pour lancer l'analyse.")

with onglet_ligues:
    saison = ap.code_saison()
    with st.spinner("Chargement des championnats..."):
        lignes = championnats(saison)
    st.subheader(f"Buts par match, saison {saison[:2]}/{saison[2:]}")
    if not lignes:
        st.warning("Données indisponibles pour le moment.")
    for i, l in enumerate(lignes, 1):
        st.markdown(f"""<div class="match"><div class="equipes">{i}. {esc(l['nom'])}</div>
<div class="chiffres"><span><b>{l['buts_match']:.2f}</b> buts/match</span><span><b>{l['over25']:.0%}</b> à +2,5</span>
<span><b>{l['btts']:.0%}</b> les deux marquent</span><span>{l['n']} matchs</span></div>
<div class="barre"><div style="width:{l['over25']*100:.0f}%"></div></div></div>""", unsafe_allow_html=True)

with onglet_fiab:
    st.write("On rejoue la saison passée : avant chaque match, le modèle ne connaît que les matchs "
             "déjà joués. On regarde si ses probabilités tombent juste et si la méthode aurait gagné de l'argent.")
    if st.button("Lancer le test (environ 1 minute)", width="stretch"):
        with st.spinner("Test en cours..."):
            r = fiabilite(top, p_min, cote_min)
        s = r["saison"]
        st.subheader(f"Saison {s[:2]}/{s[2:]}")
        if r["nb_paris"]:
            f1, f2, f3 = st.columns(3)
            f1.metric("Paris +2,5 réussis", f"{r['reussite']:.0%}")
            f2.metric("Rendement en simple", f"{r['rendement_simple']:+.1%}")
            if r.get("nb_combines"):
                f3.metric(f"Combinés gagnés", f"{r['combines_gagnes']}/{r['nb_combines']}",
                          f"{r['rendement_combine']:+.1%}")
        st.write("Calibration : la proba annoncée doit être proche du taux réel.")
        st.dataframe([{"Proba annoncée": f"{t}-{t+10} %", "Matchs": n, "Réel": f"{x:.0%}"}
                      for t, n, x in r["calibration"]], hide_index=True, width="stretch")

st.divider()
st.caption("Données : football-data.co.uk. Outil d'analyse, aucune garantie de gain. "
           "Les paris sont réservés aux majeurs et encadrés par la loi de ton pays.")
