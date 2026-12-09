"""Page Assistant : dialogue avec l'application."""
import json

import streamlit as st

import assistant as AS
import config_app as CFG
import theme
from services import ap, critique, analyse, classement
import acces
if not acces.premium():
    st.title("Assistant")
    acces.mur("Assistant réservé au Premium", "Demande tes paris en langage courant (« 5 matchs plus de 2,5 buts demain soir ») et reçois des propositions sur mesure.")
    st.stop()

AS = __import__("importlib").reload(AS)

with st.spinner("Je prépare les pronostics du moment..."):
    top_divs = tuple(ap.divs_suivis(classement(ap.code_saison()), 12))
    C = critique(top_divs)
    A = analyse(12, 10, json.dumps(C["reglages"], sort_keys=True))
ctx = {"matchs": [m for m in A["matchs"] if not ap.deja_commence(m)], "critique": C, "nom_app": CFG.NOM_APP}


def cle_api():
    try:
        return st.secrets.get("ANTHROPIC_API_KEY")
    except Exception:
        return None


CLE = cle_api() if CFG.IA_ACTIVE else None
st.title("Assistant")
st.caption(("Mode IA : je comprends les demandes libres et je m'appuie sur les pronostics et l'autocritique de l'appli."
            if CLE else "Donne ta demande exacte (type de pari, nombre de matchs, jour, heure, championnat, équipe, cote visée, "
            "mise) : je la respecte, ou je te dis pourquoi c'est impossible avec la meilleure alternative.")
           + f" {len(ctx['matchs'])} matchs à venir analysés.")

s = st.session_state
s.setdefault("chat", [])          # messages affichés
s.setdefault("chat_api", [])      # historique complet pour l'IA
s.setdefault("chat_crit", None)   # derniers critères (mode intégré)
s.setdefault("prefs", {})

if not s.chat:
    s.chat.append({"role": "assistant", "content":
                   "Bonjour ! Dis-moi exactement ce que tu veux, par exemple : « 4 matchs plus de 2,5 buts demain après 18h », "
                   "« 3 matchs les deux équipes marquent en Premier League ce week-end », « combiné de 4 matchs cote 10 "
                   "samedi », « 2 matchs over 1,5 et 2 matchs double chance aujourd'hui » ou « 4 matchs dont le PSG gagne ». "
                   "Si ta demande n'est pas possible, je te dis pourquoi et je te propose ce qui s'en rapproche le plus."})

exemples = ["5 matchs plus de 2,5 buts aujourd'hui", "3 matchs les deux équipes marquent demain",
            "Combiné de 4 matchs cote 10 ce week-end", "Quels matchs ce soir ?",
            "Meilleur pari de chaque match, 4 matchs", "Les mêmes paris mais d'autres matchs", "Qu'as-tu appris ?"]
choix = st.pills("Idées", exemples, selection_mode="single", label_visibility="collapsed", key=f"pill_{len(s.chat)}")

for msg in s.chat:
    with st.chat_message(msg["role"], avatar="⚽" if msg["role"] == "assistant" else None):
        st.markdown(msg["content"])

question = st.chat_input("Écris ta demande...") or choix
if question:
    s.chat.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant", avatar="⚽"):
        with st.spinner("Je regarde les matchs..."):
            texte = None
            if CLE:
                try:
                    texte, _ = AS.repondre_ia(CLE, s.chat_api, question, ctx, s.prefs)
                except Exception as e:  # repli sur le mode intégré si l'IA est indisponible
                    texte = None
                    s.chat_api = []
                    st.caption(f"Mode IA indisponible pour le moment ({type(e).__name__}), réponse en mode intégré.")
            if texte is None:
                texte, s.chat_crit = AS.repondre_local(question, ctx, s.chat_crit)
        st.markdown(texte)
    s.chat.append({"role": "assistant", "content": texte})

c1, c2 = st.columns(2)
if c1.button("Nouvelle conversation", width="stretch"):
    s.chat, s.chat_api, s.chat_crit = [], [], None
    st.rerun()
c2.page_link("vues/appli.py", label="Ouvrir le constructeur de combinés", icon=":material/tune:")
theme.bandeau_18()
