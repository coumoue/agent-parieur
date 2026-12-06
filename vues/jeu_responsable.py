"""Jeu responsable."""
import streamlit as st

import theme

st.title("Jeu responsable")
st.write("Parier doit rester un loisir. Voici nos règles et quelques repères pour garder le contrôle.")
st.markdown("""
**Nos engagements**
- Service réservé aux personnes de 18 ans et plus.
- Chaque combiné affiche sa vraie chance de réussite, souvent faible.
- Nous publions nos taux de réussite réels, points faibles compris.
- Nous ne promettons jamais de gains et ne prenons aucune mise.

**Les bons réflexes**
- Fixe un budget par semaine et ne le dépasse jamais.
- Ne mise jamais l'argent du loyer, de la nourriture, de l'école ou de la santé.
- Ne cherche pas à « te refaire » après une perte.
- Fais des pauses et ne parie pas sous le coup de l'émotion ou de l'alcool.
- Ne parie qu'auprès d'opérateurs agréés dans ton pays.

**Les signaux d'alerte**
- Tu mises plus que prévu ou tu empruntes pour parier.
- Tu caches tes paris à tes proches.
- Tu penses aux paris en permanence ou tu te sens irritable sans parier.
- Les paris ont des conséquences sur ton travail, tes études ou ta famille.

**Besoin d'aide ?**
Parles-en à un proche ou à un médecin. Ton opérateur de paris agréé doit aussi te proposer des limites de dépôt et
l'auto-exclusion : n'hésite pas à les demander. Si tu reconnais plusieurs signaux d'alerte, fais une pause dès maintenant.
""")
theme.bandeau_18()
