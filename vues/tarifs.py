"""Page Premium et tarifs."""
import streamlit as st

import acces
import config_app as CFG
import theme
from services import esc

st.title("Gratuit ou Premium")
html = "<div class='offres'>"
for o in CFG.OFFRES:
    html += (f"<div class='offre{' vedette' if o.get('vedette') else ''}'>"
             + ("<span class='tag'>Recommandé</span>" if o.get("vedette") else "")
             + f"<h3>{esc(o['nom'])}</h3><div class='prix'>{esc(o['prix'])}</div><div class='per'>{esc(o['periode'])}</div><ul>"
             + "".join(f"<li>{esc(a)}</li>" for a in o["avantages"]) + "</ul></div>")
st.markdown(html + "</div>", unsafe_allow_html=True)
st.subheader("Comment passer en Premium")
contact = " ou ".join(x for x in (f"WhatsApp {CFG.WHATSAPP}" if CFG.rempli(CFG.WHATSAPP) else "",
                                  CFG.EMAIL_CONTACT if CFG.rempli(CFG.EMAIL_CONTACT) else "") if x)
st.markdown(f"""<div class='etapes'>
<div class='etape'>Paie {CFG.PRIX_PREMIUM} par {CFG.MOYENS_PAIEMENT}{(" et contacte-nous : " + esc(contact)) if contact else ", puis contacte-nous (page Contact)"}.</div>
<div class='etape'>Tu reçois ton code personnel par message.</div>
<div class='etape'>Entre le code dans « Mon accès » : le Premium est actif pendant 30 jours, puis l'appli repasse en mode gratuit.</div>
</div>""", unsafe_allow_html=True)
if not acces.premium():
    st.page_link("vues/activer.py", label="J'ai déjà un code", icon=":material/key:")
st.caption("Un abonnement donne accès à des analyses statistiques. Il ne garantit aucun gain et ne constitue pas un "
           "conseil financier. Aucune mise n'est prise par ce service.")
theme.bandeau_18()
