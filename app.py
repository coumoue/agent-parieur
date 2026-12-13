"""Agent parieur : application web de pronostics foot (point d'entrée et navigation).
Lancer en local :  streamlit run app.py   (fonctionne sur téléphone et PC)."""
import importlib

import streamlit as st

import config_app as CFG
import services  # noqa: F401  (recharge le moteur)
import theme
import acces

CFG = importlib.reload(CFG)
acces = importlib.reload(acces)
importlib.reload(theme)
importlib.reload(services)

st.set_page_config(page_title=CFG.NOM_APP, page_icon="⚽", layout="centered", initial_sidebar_state="collapsed")
theme.appliquer()
services.prechauffer()
theme.css_pages()

acces.restaurer()      # reprend la connexion après une actualisation (moins de 5 min d'inactivité)
acces.appareil()       # « Se souvenir de moi » : appareil mémorisé = reconnexion automatique
acces.initialiser()
acces.memoriser()
if st.session_state.get("message_acces"):
    st.warning(st.session_state.pop("message_acces"))

# Contrôle d'âge : obligatoire pour un service lié aux paris
if not st.session_state.get("majeur"):
    st.markdown(f"""<div class="land"><div class="terrain"></div><h1>{CFG.NOM_APP}</h1>
<p>{CFG.SLOGAN}</p></div>""", unsafe_allow_html=True)
    st.subheader("Ce service est réservé aux personnes majeures")
    st.write("Les pronostics proposés ici concernent des paris sportifs, interdits aux moins de 18 ans. "
             "Confirme ton âge pour continuer.")
    a, b = st.columns(2)
    if a.button("J'ai 18 ans ou plus", type="primary", width="stretch"):
        st.session_state.majeur = True
        st.rerun()
    if b.button("J'ai moins de 18 ans", width="stretch"):
        st.session_state.mineur = True
    if st.session_state.get("mineur"):
        st.error("Désolé, ce service n'est pas accessible aux mineurs.")
    acces.navigateur_appareil()
    st.stop()



@st.fragment(run_every=60)
def _presence():
    """Tant que la page est ouverte et connectée, la session reste active."""
    acces.toucher()


_presence()

pages = {
    "": [st.Page("vues/accueil.py", title="Accueil", icon=":material/home:", url_path="accueil", default=True),
         st.Page("vues/matchs.py", title="Matchs", icon=":material/live_tv:", url_path="matchs"),
         st.Page("vues/pronostics.py", title="Pronostics", icon=":material/sports_soccer:", url_path="pronostics"),
         st.Page("vues/tickets.py", title="Tickets", icon=":material/confirmation_number:", url_path="tickets"),
         st.Page("vues/resultats.py", title="Résultats", icon=":material/task_alt:", url_path="resultats"),
         st.Page("vues/classements.py", title="Classements", icon=":material/leaderboard:", url_path="classements"),
         st.Page("vues/assistant.py", title="Assistant", icon=":material/chat:", url_path="assistant"),
         st.Page("vues/tarifs.py", title="Premium", icon=":material/workspace_premium:", url_path="premium")],
    "Plus": [st.Page("vues/appli.py", title="Créer un combiné", icon=":material/tune:", url_path="combine"),
             st.Page("vues/infos.py", title="Infos", icon=":material/info:", url_path="infos")],
}
if acces.admin():
    pages["Admin"] = [st.Page("vues/admin.py", title="Codes d'accès", icon=":material/admin_panel_settings:", url_path="admin")]
import liste_matchs  # noqa: E402  (fiches de match et d'équipe, ouvertes sans recharger la page)
liste_matchs = importlib.reload(liste_matchs)
clic = liste_matchs.capter()
try:
    nav = st.navigation(pages, position="top")
except TypeError:
    nav = st.navigation(pages)
acces.navigateur_appareil()   # clé « Se souvenir de moi » (après st.navigation, sinon la page demandée est perdue)
nav.run()
if clic:
    liste_matchs.ouvrir(clic)
