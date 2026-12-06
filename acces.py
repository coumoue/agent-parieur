"""Accès Premium par code d'activation.

Chaque code est signé avec une phrase secrète (secrets Streamlit : CODE_SECRET) et contient sa date
de fin. L'appli vérifie la signature et la date : aucune base de données n'est nécessaire, et un code
inventé ou modifié est refusé. Après la date de fin, l'utilisateur repasse automatiquement en gratuit.

Secrets Streamlit attendus (Manage app > Settings > Secrets) :
    CODE_SECRET = "une longue phrase secrète"
    ADMIN_MOT_DE_PASSE = "mot de passe de l'administrateur"
    CODES_BLOQUES = []          # optionnel : codes à désactiver avant leur fin
    SUPABASE_URL = "https://xxxx.supabase.co"     # base des codes utilisés (usage unique)
    SUPABASE_CLE = "clé service_role"

Usage unique : à la première activation, le code est enregistré dans la base comme « utilisé » avec un
jeton personnel. Le même code est ensuite refusé partout ailleurs. L'accès suit le jeton (mémorisé dans
l'adresse de la page), et un seul appareil peut être connecté à la fois : s'il s'ouvre ailleurs, l'autre
appareil est déconnecté.
"""
import base64
import hashlib
import hmac
import secrets as _alea
import time
import uuid
from datetime import date, datetime, timedelta, timezone

import requests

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


# ----------------------------------------------------------------------------- base des codes utilisés

TABLE = "codes_utilises"


def base_active():
    return bool(_secret("SUPABASE_URL")) and bool(_secret("SUPABASE_CLE"))


def _req(methode, params=None, json=None, prefer=None):
    cle = str(_secret("SUPABASE_CLE"))
    h = {"apikey": cle, "Authorization": f"Bearer {cle}", "Content-Type": "application/json"}
    if prefer:
        h["Prefer"] = prefer
    url = str(_secret("SUPABASE_URL")).rstrip("/") + f"/rest/v1/{TABLE}"
    return requests.request(methode, url, params=params, json=json, headers=h, timeout=10)


def _ligne_par_jeton(jeton):
    r = _req("GET", {"jeton": f"eq.{jeton}", "select": "*"})
    r.raise_for_status()
    return (r.json() or [None])[0]


def codes_utilises():
    r = _req("GET", {"select": "*", "order": "active_le.desc"})
    r.raise_for_status()
    return r.json()


def liberer(code):
    """Admin : rend un code de nouveau utilisable (ex. le client a changé de téléphone)."""
    r = _req("DELETE", {"code": f"eq.{normaliser(code)}"})
    r.raise_for_status()


def _id_session():
    return st.session_state.setdefault("id_session", uuid.uuid4().hex)


# ----------------------------------------------------------------------------- état de la session

def _sortir(message=None):
    s = st.session_state
    for k in ("code_premium", "jeton", "jeton_ok", "verif_t"):
        s.pop(k, None)
    s["fin_premium"] = None
    for k in ("code", "acces"):
        if k in st.query_params:
            del st.query_params[k]
    if message:
        s["message_acces"] = message


def initialiser():
    """À appeler à chaque affichage : reprend l'accès mémorisé dans l'adresse et revérifie tout."""
    s = st.session_state
    if base_active():
        jeton = s.get("jeton") or st.query_params.get("acces")
        if "code" in st.query_params:          # ancien format : le code ne doit plus circuler dans l'adresse
            del st.query_params["code"]
        if not jeton:
            return
        if s.get("jeton_ok") and time.time() - s.get("verif_t", 0) < 30:
            return                             # revérifié il y a moins de 30 s
        try:
            ligne = _ligne_par_jeton(jeton)
        except Exception:
            return                             # base injoignable : on garde l'état actuel
        if not ligne:
            return _sortir("Cet accès n'est plus valable. Entre un nouveau code.")
        fin, err = verifier(ligne["code"])
        if err:
            return _sortir(err)
        sid = _id_session()
        if ligne.get("session") != sid:
            if s.get("jeton_ok"):              # j'étais connecté, quelqu'un a ouvert l'accès ailleurs
                return _sortir("Ton accès Premium a été ouvert sur un autre appareil : cet appareil est déconnecté. "
                               "Un code ne peut servir qu'à une seule personne.")
            try:                               # nouvelle visite : cet appareil devient l'appareil actif
                _req("PATCH", {"jeton": f"eq.{jeton}"}, {"session": sid, "active_le": datetime.now(timezone.utc).isoformat()}).raise_for_status()
            except Exception:
                return
        s.update(jeton=jeton, jeton_ok=True, verif_t=time.time(), code_premium=ligne["code"], fin_premium=fin)
        st.query_params["acces"] = jeton
        return
    # Sans base : vérification simple du code (il reste partageable)
    code = s.get("code_premium") or st.query_params.get("code")
    if code:
        fin, err = verifier(code)
        if err:
            _sortir()
        else:
            s["code_premium"], s["fin_premium"] = normaliser(code), fin
            st.query_params["code"] = normaliser(code)


def activer(texte):
    """Retourne (ok, message). Le mot de passe admin ouvre le mode administrateur."""
    s = st.session_state
    if est_admin_mdp(texte):
        s["admin"] = True
        return True, "Mode administrateur activé."
    fin, err = verifier(texte)
    if err:
        return False, err
    code = normaliser(texte)
    if base_active():
        jeton = _alea.token_urlsafe(16)
        try:
            r = _req("POST", json={"code": code, "jeton": jeton, "session": _id_session(), "fin": fin.isoformat()},
                     prefer="return=minimal")
        except Exception:
            return False, "Activation impossible pour le moment. Réessaie dans quelques minutes."
        if r.status_code == 409:
            return False, "Ce code a déjà été utilisé. Chaque code est personnel et ne sert qu'une seule fois."
        if r.status_code >= 300:
            return False, "Activation impossible pour le moment. Réessaie dans quelques minutes."
        s.update(jeton=jeton, jeton_ok=True, verif_t=time.time(), code_premium=code, fin_premium=fin)
        st.query_params["acces"] = jeton
    else:
        s["code_premium"], s["fin_premium"] = code, fin
        st.query_params["code"] = code
    return True, f"Premium activé jusqu'au {fin:%d/%m/%Y}. Bon match !"


def desactiver():
    _sortir()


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
