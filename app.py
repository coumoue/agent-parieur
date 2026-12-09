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
theme.css_pages()

acces.restaurer()      # reprend la connexion après une actualisation (moins de 5 min d'inactivité)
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
    st.stop()



@st.fragment(run_every=60)
def _presence():
    """Tant que la page est ouverte et connectée, la session reste active."""
    acces.toucher()


_presence()

pages = {
    "": [st.Page("vues/accueil.py", title="Accueil", icon=":material/home:", url_path="accueil", default=True),
         st.Page("vues/direct.py", title="En direct", icon=":material/live_tv:", url_path="direct"),
         st.Page("vues/calendrier.py", title="Calendrier", icon=":material/calendar_month:", url_path="calendrier"),
         st.Page("vues/pronostics.py", title="Pronostics", icon=":material/sports_soccer:", url_path="pronostics"),
         st.Page("vues/tickets.py", title="Tickets", icon=":material/confirmation_number:", url_path="tickets"),
         st.Page("vues/resultats.py", title="Résultats", icon=":material/task_alt:", url_path="resultats"),
         st.Page("vues/classements.py", title="Classements", icon=":material/leaderboard:", url_path="classements"),
         st.Page("vues/favoris.py", title="Favoris", icon=":material/star:", url_path="favoris"),
         st.Page("vues/assistant.py", title="Assistant", icon=":material/chat:", url_path="assistant"),
         st.Page("vues/tarifs.py", title="Premium", icon=":material/workspace_premium:", url_path="premium"),
         st.Page("vues/activer.py", title="Mon accès",
                 icon=":material/key:", url_path="acces")],
    "Plus": [st.Page("vues/appli.py", title="Créer un combiné", icon=":material/tune:", url_path="combine"),
             st.Page("vues/faq.py", title="FAQ", icon=":material/help:", url_path="faq"),
             st.Page("vues/jeu_responsable.py", title="Jeu responsable", icon=":material/health_and_safety:", url_path="jeu-responsable"),
             st.Page("vues/contact.py", title="Contact", icon=":material/mail:", url_path="contact"),
             st.Page("vues/legal.py", title="Mentions légales et CGU", icon=":material/gavel:", url_path="mentions-legales"),
             st.Page("vues/confidentialite.py", title="Confidentialité", icon=":material/lock:", url_path="confidentialite")],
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
nav.run()
if clic:
    liste_matchs.ouvrir(clic)
