"""Contact."""
import streamlit as st

import config_app as CFG
import theme

st.title("Contact")
st.write("Une question, une suggestion, un abonnement ? Écris-nous.")
st.markdown(f"- **E-mail** : {CFG.EMAIL_CONTACT}\n- **WhatsApp** : {CFG.WHATSAPP}")
st.caption("Nous répondons en général sous 24 heures, du lundi au samedi.")
theme.bandeau_18()
