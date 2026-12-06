"""Politique de confidentialité."""
import streamlit as st

import config_app as CFG
import theme

st.title("Politique de confidentialité")
st.warning("Modèle à faire relire par un juriste avant la commercialisation.")
st.markdown(f"""
**Données collectées.** Dans sa version actuelle, le service ne demande ni nom, ni e-mail, ni numéro de téléphone.
Les combinés que tu enregistres sont conservés sur le serveur de l'application, sans lien avec ton identité.
Lors de l'ouverture des abonnements, nous collecterons uniquement ce qui est nécessaire : adresse e-mail ou numéro de
téléphone, et l'état de ton abonnement. Les paiements seront traités par un prestataire agréé : nous ne verrons jamais
tes codes de paiement.

**Utilisation.** Ces données servent uniquement à fournir le service, gérer ton abonnement et te contacter à ce sujet.
Elles ne sont ni vendues ni louées.

**Durée de conservation.** Pendant la durée de ton abonnement, puis au maximum 3 ans pour les obligations légales.

**Tes droits.** Conformément à la loi ivoirienne n° 2013-450 relative à la protection des données à caractère personnel,
tu peux demander l'accès, la rectification ou la suppression de tes données en écrivant à {CFG.EMAIL_CONTACT}.

**Hébergement.** {CFG.HEBERGEUR}.
""")
theme.bandeau_18()
