"""Page Premium : mon accès (code d'activation), offres et paiement par Wave."""
from urllib.parse import quote

import streamlit as st

import acces
import config_app as CFG
import theme
from services import esc

st.title("Premium")

# --- Mon accès : état du Premium ou saisie du code
# Message de confirmation conservé d'un affichage à l'autre (st.rerun efface ce qui est affiché avant lui).
confirmation = st.session_state.pop("activation_confirmee", None)
if confirmation:
    st.toast(confirmation, icon="✅")
    st.success(confirmation, icon="✅")

if acces.premium() and not acces.admin():
    fin = st.session_state["fin_premium"]
    st.markdown(f"<div class='vedette-tip'><h4>Premium actif <span class=prem>PREMIUM</span></h4>"
                f"<div style='color:#B8C7D6'>Valable jusqu'au <b>{fin:%d/%m/%Y}</b> "
                f"({acces.jours_restants()} jour(s) restant(s)). Ensuite, ton accès repasse en mode gratuit.</div></div>",
                unsafe_allow_html=True)
    if st.session_state.get("memo"):
        st.caption("Cet appareil est mémorisé : tu restes connecté ici, même après des jours sans venir. Sur un autre "
                   "appareil, il faudra retaper ton code, et cet appareil-ci sera alors déconnecté.")
    else:
        st.caption("Tu restes connecté sur cet appareil, même si tu actualises la page. Après 5 minutes sans connexion "
                   "ni action, il faudra remettre ton code. Ton accès ne fonctionne que sur un appareil à la fois.")
    if st.button("Se déconnecter de cet appareil", icon=":material/logout:", width="stretch"):
        acces.deconnecter()
        st.rerun()
else:
    with st.form("activation", clear_on_submit=True):
        st.markdown("**J'ai un code**" if not acces.admin() else "**Code ou mot de passe**")
        code = st.text_input("Code d'activation", placeholder="XXXX-XXXX-XXXX-XXXX", type="password",
                             label_visibility="collapsed")
        souvenir = st.checkbox("Se souvenir de moi sur cet appareil",
                               help="Cet appareil se reconnectera tout seul, sans retaper le code. Sur un autre "
                                    "appareil, le code sera demandé et cet appareil-ci sera déconnecté. "
                                    "À ne pas cocher sur un appareil partagé.")
        ok = st.form_submit_button("Activer", type="primary", width="stretch")
    if ok and code.strip():
        reussi, msg = acces.activer(code, souvenir)
        if reussi:
            st.session_state["activation_confirmee"] = (
                msg if acces.admin() else f"Ton code a bien été accepté. {msg}")
            st.rerun()
        else:
            st.error(msg, icon="❌")
    if acces.admin():
        if st.button("Se déconnecter (administrateur)", icon=":material/logout:", width="stretch"):
            acces.deconnecter()
            st.rerun()
    else:
        st.caption("Tu utilises le mode gratuit. Ton code personnel débloque le Premium pendant 30 jours ; chaque code "
                   "ne sert qu'à une personne.")

st.subheader("Gratuit ou Premium")
html = "<div class='offres'>"
for o in CFG.OFFRES:
    html += (f"<div class='offre{' vedette' if o.get('vedette') else ''}'>"
             + ("<span class='tag'>Recommandé</span>" if o.get("vedette") else "")
             + f"<h3>{esc(o['nom'])}</h3><div class='prix'>{esc(o['prix'])}</div><div class='per'>{esc(o['periode'])}</div><ul>"
             + "".join(f"<li>{esc(a)}</li>" for a in o["avantages"]) + "</ul></div>")
st.markdown(html + "</div>", unsafe_allow_html=True)

def secret(nom):
    try:
        return str(st.secrets.get(nom, "") or "")
    except Exception:
        return ""


LIEN = secret("WAVE_LIEN")
wa = secret("WHATSAPP_ADMIN") or (CFG.WHATSAPP if CFG.rempli(CFG.WHATSAPP) else CFG.WAVE_NUMERO)
wa_int = CFG.INDICATIF + "".join(c for c in wa if c.isdigit())[-10:]


def lien_whatsapp(message):
    return f"https://wa.me/{wa_int}?text={quote(message)}"


st.subheader("Payer avec Wave")
st.markdown(f"""<div class='vedette-tip' style='border-color:#1DC8F2'>
<h4 style='color:#1DC8F2'>Paiement uniquement par Wave</h4>
<div style='font-size:.9rem;color:#B8C7D6'>Montant : <b style='color:#fff;font-size:1.3rem'>{CFG.PRIX_PREMIUM}</b> pour 30 jours de Premium</div>
</div>""", unsafe_allow_html=True)

st.markdown("**1. Paie avec Wave**")
if LIEN:
    st.link_button(f"Payer {CFG.PRIX_PREMIUM} avec Wave", LIEN, type="primary", width="stretch")
    try:
        import io
        import segno
        tampon = io.BytesIO()
        segno.make(LIEN, error="m").save(tampon, kind="png", scale=8, border=2, dark="#0E1621", light="#FFFFFF")
        g, c, d = st.columns([1, 1.2, 1])
        c.image(tampon.getvalue(), caption="Sur ordinateur : scanne ce code avec l'appli Wave", width="stretch")
    except Exception:
        pass
    st.caption(f"Sur téléphone, le bouton ouvre directement Wave. Paie {CFG.PRIX_PREMIUM}.")
else:
    st.write("Clique sur le bouton : tu reçois sur WhatsApp les instructions de paiement Wave.")
    st.link_button("Recevoir les instructions de paiement", lien_whatsapp(
        f"Bonjour, je veux m'abonner au Premium {CFG.NOM_APP} ({CFG.PRIX_PREMIUM}). Comment payer par Wave ?"),
        type="primary", width="stretch")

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
        st.link_button("Envoyer sur WhatsApp", lien_whatsapp(msg), type="primary", width="stretch")
        st.caption("Joins la capture d'écran du reçu Wave dans la conversation WhatsApp.")

st.markdown("**3. Active ton Premium**")
st.write("Après vérification du paiement, tu reçois ton code personnel par message. Entre-le en haut de cette page : "
         "le Premium est actif pendant 30 jours, puis l'appli repasse en mode gratuit.")
st.caption("Un abonnement donne accès à des analyses statistiques. Il ne garantit aucun gain et ne constitue pas un "
           "conseil financier. Aucune mise n'est prise par ce service. Aucun prélèvement automatique.")
theme.bandeau_18()
