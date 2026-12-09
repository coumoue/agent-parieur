"""Page Activer Premium : saisie du code d'activation."""
import streamlit as st

import acces
import config_app as CFG
import theme

st.title("Mon accès")
if acces.premium() and not acces.admin():
    fin = st.session_state["fin_premium"]
    st.markdown(f"<div class='vedette-tip'><h4>Premium actif <span class=prem>PREMIUM</span></h4>"
                f"<div style='color:#B8C7D6'>Valable jusqu'au <b>{fin:%d/%m/%Y}</b> "
                f"({acces.jours_restants()} jour(s) restant(s)). Ensuite, ton accès repasse en mode gratuit.</div></div>",
                unsafe_allow_html=True)
    st.info("Tu restes connecté sur cet appareil, même si tu actualises la page. Après 5 minutes sans connexion "
            "ni action, il faudra remettre ton code. Ton accès ne fonctionne que sur un appareil à la fois : "
            "s'il est ouvert ailleurs, cet appareil est déconnecté.")
else:
    if not acces.admin():
        st.write("Tu utilises le mode **gratuit**. Entre ton code personnel pour débloquer le Premium pendant 1 mois. "
                 "Chaque code ne sert qu'une seule fois, pour une seule personne.")
    with st.form("activation", clear_on_submit=True):
        code = st.text_input("Code d'activation", placeholder="XXXX-XXXX-XXXX-XXXX", type="password")
        ok = st.form_submit_button("Activer", type="primary", width="stretch")
    if ok and code.strip():
        reussi, msg = acces.activer(code)
        (st.success if reussi else st.error)(msg)
        if reussi:
            st.rerun()
    if not acces.admin():
        st.page_link("vues/tarifs.py", label=f"Pas encore de code ? Premium à {CFG.PRIX_PREMIUM} par mois",
                     icon=":material/workspace_premium:")
theme.bandeau_18()
