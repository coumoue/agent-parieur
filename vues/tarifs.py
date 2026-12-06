"""Page Premium : offres et paiement par Wave."""
from urllib.parse import quote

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

num = CFG.WAVE_NUMERO
num_aff = " ".join(num[i:i + 2] for i in range(0, len(num), 2))
wa = CFG.WHATSAPP if CFG.rempli(CFG.WHATSAPP) else num
wa_int = CFG.INDICATIF + "".join(c for c in wa if c.isdigit())[-10:]

st.subheader("Payer avec Wave")
st.markdown(f"""<div class='vedette-tip' style='border-color:#1DC8F2'>
<h4 style='color:#1DC8F2'>Paiement uniquement par Wave</h4>
<div style='font-size:.9rem;color:#B8C7D6'>Montant : <b style='color:#fff;font-size:1.3rem'>{CFG.PRIX_PREMIUM}</b> pour 30 jours de Premium</div>
<div style='font-size:.9rem;color:#B8C7D6;margin-top:6px'>Numéro Wave : <b style='color:#fff;font-size:1.3rem;letter-spacing:.04em'>{num_aff}</b></div>
</div>""", unsafe_allow_html=True)

st.markdown("**1. Envoie le paiement**")
if CFG.WAVE_LIEN:
    st.link_button(f"Payer {CFG.PRIX_PREMIUM} avec Wave", CFG.WAVE_LIEN, type="primary", width="stretch")
else:
    st.write(f"Ouvre ton appli Wave, choisis « Envoyer », entre le numéro ci-dessous et le montant de {CFG.PRIX_PREMIUM}.")
    st.code(num, language=None)

st.markdown("**2. Envoie ta preuve de paiement**")
with st.form("preuve"):
    a, b = st.columns(2)
    nom = a.text_input("Ton nom")
    tel = b.text_input("Numéro Wave utilisé pour payer")
    ref = st.text_input("Référence de la transaction Wave (facultatif)", help="Elle figure dans le reçu Wave.")
    envoye = st.form_submit_button("Préparer mon message", width="stretch")
if envoye:
    if not nom.strip() or not tel.strip():
        st.error("Indique ton nom et le numéro Wave utilisé pour payer.")
    else:
        msg = (f"Bonjour, j'ai payé {CFG.PRIX_PREMIUM} par Wave pour le Premium {CFG.NOM_APP}.\n"
               f"Nom : {nom.strip()}\nNuméro Wave : {tel.strip()}" + (f"\nRéférence : {ref.strip()}" if ref.strip() else ""))
        st.link_button("Envoyer sur WhatsApp", f"https://wa.me/{wa_int}?text={quote(msg)}", type="primary", width="stretch")
        st.caption("Joins la capture d'écran du reçu Wave dans la conversation WhatsApp.")

st.markdown("**3. Active ton Premium**")
st.write("Après vérification du paiement, tu reçois ton code personnel par message. Entre-le dans « Mon accès » : "
         "le Premium est actif pendant 30 jours, puis l'appli repasse en mode gratuit.")
if not acces.premium():
    st.page_link("vues/activer.py", label="J'ai déjà un code", icon=":material/key:")
st.caption("Un abonnement donne accès à des analyses statistiques. Il ne garantit aucun gain et ne constitue pas un "
           "conseil financier. Aucune mise n'est prise par ce service. Aucun prélèvement automatique.")
theme.bandeau_18()
