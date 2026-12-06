"""Accès Premium par code d'activation.

Chaque code est signé avec une phrase secrète (secrets Streamlit : CODE_SECRET) et contient sa date
de fin. L'appli vérifie la signature et la date : aucune base de données n'est nécessaire, et un code
inventé ou modifié est refusé. Après la date de fin, l'utilisateur repasse automatiquement en gratuit.

Secrets Streamlit attendus (Manage app > Settings > Secrets) :
    CODE_SECRET = "une longue phrase secrète"
    ADMIN_MOT_DE_PASSE = "mot de passe de l'administrateur"
    CODES_BLOQUES = []          # optionnel : codes à désactiver avant leur fin
"""
import base64
import hashlib
import hmac
import secrets as _alea
from datetime import date, timedelta

import streamlit as st

ORIGINE = date(2026, 1, 1)
DUREE_JOURS = 30


def _secret(nom, defaut=None):
    try:
        return st.secrets.get(nom, defaut)
    except Exception:
        return defaut


def configure():
    return bool(_secret("CODE_SECRET")) and bool(_secret("ADMIN_MOT_DE_PASSE"))


def _signature(corps):
    return hmac.new(str(_secret("CODE_SECRET")).encode(), corps, hashlib.sha256).digest()[:5]


def _formater(brut):
    t = base64.b32encode(brut).decode().rstrip("=")
    return "-".join(t[i:i + 4] for i in range(0, len(t), 4))


def normaliser(code):
    return "".join(ch for ch in str(code).upper() if ch.isalnum())


def creer_code(debut=None, jours=DUREE_JOURS):
    """Nouveau code personnel valable `jours` jours à partir de `debut` (aujourd'hui par défaut)."""
    fin = (debut or date.today()) + timedelta(days=jours)
    corps = (fin - ORIGINE).days.to_bytes(2, "big") + _alea.token_bytes(3)
    return _formater(corps + _signature(corps)), fin


def verifier(code):
    """(fin, None) si le code est valable, sinon (fin ou None, message d'erreur)."""
    if not _secret("CODE_SECRET"):
        return None, "L'activation n'est pas encore disponible."
    t = normaliser(code)
    try:
        brut = base64.b32decode(t + "=" * (-len(t) % 8))
    except Exception:
        return None, "Code invalide. Vérifie qu'il est bien recopié."
    if len(brut) != 10 or not hmac.compare_digest(_signature(brut[:5]), brut[5:]):
        return None, "Code invalide. Vérifie qu'il est bien recopié."
    if t in {normaliser(c) for c in (_secret("CODES_BLOQUES", []) or [])}:
        return None, "Ce code a été désactivé. Contacte-nous."
    fin = ORIGINE + timedelta(days=int.from_bytes(brut[:2], "big"))
    if date.today() > fin:
        return fin, f"Ce code a expiré le {fin:%d/%m/%Y}. Renouvelle ton abonnement pour retrouver le Premium."
    return fin, None


def est_admin_mdp(texte):
    mdp = _secret("ADMIN_MOT_DE_PASSE")
    return bool(mdp) and hmac.compare_digest(str(texte).strip().encode(), str(mdp).encode())


# ----------------------------------------------------------------------------- état de la session

def initialiser():
    """À appeler à chaque affichage : reprend le code mémorisé dans l'adresse et revérifie la date."""
    s = st.session_state
    code = s.get("code_premium") or st.query_params.get("code")
    if code:
        fin, err = verifier(code)
        if err:
            s.pop("code_premium", None); s["fin_premium"] = None
            if "code" in st.query_params:
                del st.query_params["code"]
        else:
            s["code_premium"], s["fin_premium"] = normaliser(code), fin
            st.query_params["code"] = normaliser(code)   # garde l'accès si la page est rechargée ou mise en favori


def activer(texte):
    """Retourne (ok, message). Le mot de passe admin ouvre le mode administrateur."""
    s = st.session_state
    if est_admin_mdp(texte):
        s["admin"] = True
        return True, "Mode administrateur activé."
    fin, err = verifier(texte)
    if err:
        return False, err
    s["code_premium"], s["fin_premium"] = normaliser(texte), fin
    st.query_params["code"] = normaliser(texte)
    return True, f"Premium activé jusqu'au {fin:%d/%m/%Y}. Bon match !"


def desactiver():
    s = st.session_state
    s.pop("code_premium", None); s["fin_premium"] = None
    if "code" in st.query_params:
        del st.query_params["code"]


def premium():
    s = st.session_state
    return bool(s.get("admin")) or (s.get("fin_premium") is not None and date.today() <= s["fin_premium"])


def admin():
    return bool(st.session_state.get("admin"))


def jours_restants():
    fin = st.session_state.get("fin_premium")
    return (fin - date.today()).days if fin else None


def mur(titre="Réservé aux membres Premium", texte=None):
    """Bloc affiché à la place d'une fonction Premium en mode gratuit."""
    import config_app as CFG
    st.markdown(f"<div class='vedette-tip'><h4>🔒 {titre}</h4><div style='color:#B8C7D6'>"
                f"{texte or 'Passe en Premium pour ' + CFG.PRIX_PREMIUM + ' par mois et débloque toutes les fonctions.'}"
                "</div></div>", unsafe_allow_html=True)
    a, b = st.columns(2)
    a.page_link("vues/activer.py", label="J'ai un code", icon=":material/key:", width="stretch")
    b.page_link("vues/tarifs.py", label="Passer en Premium", icon=":material/workspace_premium:", width="stretch")
