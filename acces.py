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
jeton personnel. Son propriétaire peut le retaper plus tard (après une déconnexion), mais un seul appareil
peut être connecté à la fois : s'il s'ouvre ailleurs, l'autre appareil est déconnecté.

Connexion mémorisée : après la première connexion, le navigateur garde un cookie de session (identifiant
aléatoire, rien de secret dedans). Le serveur associe cet identifiant à l'état de la visite (18 ans confirmés,
Premium, admin) et à l'heure de la dernière activité. Une actualisation de la page reprend donc la session,
sauf après 5 minutes sans aucune connexion ni action : il faut alors repasser par l'accueil et remettre son code.
"""
import base64
import hashlib
import hmac
import secrets as _alea
import threading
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
    _nettoyer_adresse()
    if message:
        s["message_acces"] = message


def _nettoyer_adresse():
    """Les anciennes versions mettaient l'accès dans l'adresse (?acces= / ?code=) : on l'enlève, la
    connexion est désormais mémorisée par le cookie de session, avec expiration après inactivité."""
    for k in ("code", "acces"):
        if k in st.query_params:
            del st.query_params[k]


def initialiser():
    """À appeler à chaque affichage : revérifie l'accès Premium de la session."""
    s = st.session_state
    _nettoyer_adresse()
    if base_active():
        jeton = s.get("jeton")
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
            try:                               # reprise de session : cet appareil redevient l'appareil actif
                _prendre_la_main(jeton)
            except Exception:
                return
        s.update(jeton=jeton, jeton_ok=True, verif_t=time.time(), code_premium=ligne["code"], fin_premium=fin)
        return
    # Sans base : vérification simple du code (il reste partageable)
    code = s.get("code_premium")
    if code:
        fin, err = verifier(code)
        if err:
            _sortir(err)
        else:
            s["code_premium"], s["fin_premium"] = normaliser(code), fin


def _prendre_la_main(jeton):
    _req("PATCH", {"jeton": f"eq.{jeton}"},
         {"session": _id_session(), "active_le": datetime.now(timezone.utc).isoformat()}).raise_for_status()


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
        if r.status_code == 409:               # code déjà activé : son propriétaire se reconnecte
            try:                               # (l'appareil connecté avant, s'il y en a un, est déconnecté)
                q = _req("GET", {"code": f"eq.{code}", "select": "*"})
                q.raise_for_status()
                jeton = q.json()[0]["jeton"]
                _prendre_la_main(jeton)
            except Exception:
                return False, "Connexion impossible pour le moment. Réessaie dans quelques minutes."
        elif r.status_code >= 300:
            return False, "Activation impossible pour le moment. Réessaie dans quelques minutes."
        s.update(jeton=jeton, jeton_ok=True, verif_t=time.time(), code_premium=code, fin_premium=fin)
    else:
        s["code_premium"], s["fin_premium"] = code, fin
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


# ----------------------------------------------------------------------------- connexion mémorisée

INACTIVITE_MAX = 5 * 60        # secondes sans connexion ni action avant de devoir se reconnecter
COOKIE = "ap_session"


@st.cache_resource
def _sessions():
    """Sessions connues du serveur : identifiant -> état de la visite et heure de dernière activité.
    En mémoire : un redémarrage de l'appli (mise à jour) oblige simplement à se reconnecter."""
    return {"verrou": threading.Lock(), "d": {}}


def _etat(s):
    return {"majeur": bool(s.get("majeur")), "admin": bool(s.get("admin")),
            "jeton": s.get("jeton") if base_active() else None,
            "code": None if base_active() else s.get("code_premium")}


def _expirer(message=True):
    s = st.session_state
    connecte = bool(s.get("admin") or s.get("fin_premium"))
    _sortir()
    for k in ("admin", "majeur", "sess"):
        s.pop(k, None)
    s["_cookie"] = "effacer"
    if message:
        s["message_acces"] = ("Tu as été déconnecté après 5 minutes d'inactivité. Remets ton code pour retrouver le Premium."
                              if connecte else "Session expirée après 5 minutes d'inactivité.")


def restaurer():
    """Début de chaque affichage. À l'ouverture de la page (ou après une actualisation), reprend la session
    mémorisée dans le navigateur si elle a servi il y a moins de 5 min. Ensuite, vérifie l'inactivité."""
    s = st.session_state
    S = _sessions()
    if not s.get("_restaure"):
        s["_restaure"] = True
        try:
            tok = st.context.cookies.get(COOKIE)
        except Exception:
            tok = None
        if not tok or tok not in S["d"]:       # repli : identifiant de session gardé dans l'adresse (?s=)
            tok = st.query_params.get("s") or tok
        if tok:
            with S["verrou"]:
                e = S["d"].get(tok)
                if e and time.time() - e["t"] > INACTIVITE_MAX:
                    S["d"].pop(tok, None)
            if e and e.get("nav") and e["nav"] != _navigateur():
                e = None                       # adresse copiée sur un autre appareil : on ne reprend pas
            if not e:
                s["_cookie"] = "effacer"
            elif time.time() - e["t"] > INACTIVITE_MAX:
                s["_cookie"] = "effacer"
                if e.get("admin") or e.get("jeton") or e.get("code"):
                    s["message_acces"] = ("Tu as été déconnecté après 5 minutes d'inactivité. "
                                          "Remets ton code pour retrouver le Premium.")
            else:
                s["sess"] = tok
                s["majeur"] = e["majeur"] or s.get("majeur", False)
                if e["admin"]:
                    s["admin"] = True
                if e["jeton"]:
                    s["jeton"] = e["jeton"]
                if e["code"]:
                    s["code_premium"] = e["code"]
        return
    toucher(rerun=False)


def toucher(rerun=True):
    """Note une activité (action ou page ouverte). Si la session était restée plus de 5 min sans
    connexion (téléphone en veille, réseau coupé...), elle est fermée."""
    s = st.session_state
    tok = s.get("sess")
    if not tok:
        return
    S = _sessions()
    with S["verrou"]:
        e = S["d"].get(tok)
        if e and time.time() - e["t"] <= INACTIVITE_MAX:
            e["t"] = time.time()
            return
        S["d"].pop(tok, None)
    _expirer()
    if rerun:
        st.rerun(scope="app")


def memoriser():
    """Fin de la partie commune de chaque affichage : enregistre l'état de la visite côté serveur et
    dépose (ou efface) le cookie de session dans le navigateur."""
    s = st.session_state
    S = _sessions()
    maintenant = time.time()
    if s.get("majeur"):
        tok = s.get("sess") or _alea.token_urlsafe(24)
        s["sess"] = tok
        with S["verrou"]:
            S["d"][tok] = {**_etat(s), "t": maintenant, "nav": _navigateur()}
            for k in [k for k, e in S["d"].items() if maintenant - e["t"] > 3600]:
                del S["d"][k]
        if s.get("_cookie") != tok:
            _ecrire_cookie(tok)
            s["_cookie_n"] = s.get("_cookie_n", 0) + 1
            if s["_cookie_n"] >= 3:            # écrit sur 3 affichages pour être sûr qu'il est passé
                s["_cookie"], s["_cookie_n"] = tok, 0
        if st.query_params.get("s") != tok:     # aussi dans l'adresse : une actualisation la conserve
            st.query_params["s"] = tok
    else:
        if "s" in st.query_params:
            del st.query_params["s"]
        if s.get("_cookie") == "effacer":
            _ecrire_cookie(None)


def _navigateur():
    """Empreinte du navigateur (type d'appareil) : une adresse partagée ne reprend pas la session ailleurs."""
    try:
        ua = st.context.headers.get("User-Agent") or ""
    except Exception:
        ua = ""
    return hashlib.sha256(ua.encode()).hexdigest()[:16]


def _ecrire_cookie(valeur):
    attr = f"{COOKIE}={valeur}; max-age=2592000" if valeur else f"{COOKIE}=; max-age=0"
    js = ("(function(){var c='" + attr + "; path=/; SameSite=Lax';"
          "try{if(window.top.location.protocol==='https:')c+='; Secure'}catch(e){}"
          "try{document.cookie=c}catch(e){}try{window.parent.document.cookie=c}catch(e){}})();")
    try:
        st.html(f"<span class='ap-cookie'></span><script>{js}</script>", unsafe_allow_javascript=True)
    except TypeError:                          # ancienne version de Streamlit
        import streamlit.components.v1 as components
        components.html(f"<script>{js}</script>", height=0)
