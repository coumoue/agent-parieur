"""Page Tarifs."""
import streamlit as st

import config_app as CFG
import theme
from services import esc

st.title("Nos offres")
if not CFG.PAIEMENT_ACTIF:
    st.success("Période de lancement : toutes les fonctionnalités sont accessibles gratuitement.")
html = "<div class='offres'>"
for o in CFG.OFFRES:
    html += (f"<div class='offre{' vedette' if o.get('vedette') else ''}'>"
             + ("<span class='tag'>Le plus choisi</span>" if o.get("vedette") else "")
             + f"<h3>{esc(o['nom'])}</h3><div class='prix'>{esc(o['prix'])}</div><div class='per'>{esc(o['periode'])}</div><ul>"
             + "".join(f"<li>{esc(a)}</li>" for a in o["avantages"]) + "</ul></div>")
st.markdown(html + "</div>", unsafe_allow_html=True)
st.write("Paiement par Orange Money, MTN MoMo, Moov Money, Wave ou carte bancaire"
         + (". " if CFG.PAIEMENT_ACTIF else " : bientôt disponible. ")
         + "Sans engagement, résiliable à tout moment.")
if not CFG.PAIEMENT_ACTIF:
    st.page_link("vues/contact.py", label="Être prévenu à l'ouverture des abonnements", icon=":material/notifications:")
st.caption("Un abonnement donne accès à des analyses statistiques. Il ne garantit aucun gain et ne constitue pas un "
           "conseil financier. Aucune mise n'est prise par ce service.")
theme.bandeau_18()
