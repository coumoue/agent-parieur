"""Page Infos : FAQ, jeu responsable, contact, mentions légales et confidentialité réunis."""
import os
import runpy

import streamlit as st


RUBRIQUES = {"FAQ": "faq", "Jeu responsable": "jeu_responsable", "Contact": "contact",
             "Mentions légales et CGU": "legal", "Confidentialité": "confidentialite"}
choix = st.segmented_control("Rubrique", list(RUBRIQUES), default="FAQ", label_visibility="collapsed",
                             key="infos_rubrique") or "FAQ"
# Chaque rubrique garde son propre fichier (plus simple à modifier) ; seule la rubrique choisie est affichée.
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), f"{RUBRIQUES[choix]}.py"))
