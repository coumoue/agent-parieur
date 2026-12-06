"""Agent parieur : application web de pronostics foot (point d'entrée et navigation).
Lancer en local :  streamlit run app.py   (fonctionne sur téléphone et PC)."""
import importlib

import streamlit as st

import config_app as CFG
import services  # noqa: F401  (recharge le moteur)
import theme

CFG = importlib.reload(CFG)
importlib.reload(theme)
importlib.reload(services)

st.set_page_config(page_title=CFG.NOM_APP, page_icon="⚽", layout="centered", initial_sidebar_state="collapsed")
theme.appliquer()
theme.css_pages()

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

pages = {
    "": [st.Page("vues/accueil.py", title="Accueil", url_path="accueil", default=True),
         st.Page("vues/appli.py", title="Pronostics", url_path="pronostics"),
         st.Page("vues/assistant.py", title="Assistant", url_path="assistant"),
         st.Page("vues/tarifs.py", title="Tarifs", url_path="tarifs"),
         st.Page("vues/faq.py", title="FAQ", url_path="faq")],
    "Infos": [st.Page("vues/jeu_responsable.py", title="Jeu responsable", url_path="jeu-responsable"),
              st.Page("vues/contact.py", title="Contact", url_path="contact"),
              st.Page("vues/legal.py", title="Mentions légales et CGU", url_path="mentions-legales"),
              st.Page("vues/confidentialite.py", title="Confidentialité", url_path="confidentialite")],
}
try:
    nav = st.navigation(pages, position="top")
except TypeError:
    nav = st.navigation(pages)
nav.run()
