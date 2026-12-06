"""Contact."""
import streamlit as st

import config_app as CFG
import theme

st.title("Contact")
st.write("Une question, une suggestion, un abonnement ? Écris-nous.")
lignes = [f"- **{n}** : {v}" for n, v in (("E-mail", CFG.EMAIL_CONTACT), ("WhatsApp", CFG.WHATSAPP)) if CFG.rempli(v)]
if lignes:
    st.markdown("\n".join(lignes))
st.caption("Nous répondons en général sous 24 heures, du lundi au samedi.")
theme.bandeau_18()
