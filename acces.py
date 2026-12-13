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

« Se souvenir de moi » (case sous le champ du code) : l'appareil reçoit une clé aléatoire, gardée dans le
navigateur (localStorage + cookie « ap_appareil »). Le code lui-même n'y est jamais écrit. Avec la base, seule
l'empreinte (SHA-256) de la clé est stockée, à la place du jeton du code : à chaque nouvelle saisie du code sur un
appareil, le jeton est renouvelé, donc les autres appareils sont déconnectés ET oubliés (il faut y retaper le code).
Un appareil mémorisé se reconnecte seul, sans limite de temps, jusqu'à la fin du code ou « Se déconnecter ».
Sans base, la clé est le code signé (HMAC) : pas de déconnexion des autres appareils, comme pour les codes.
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
    if t in codes_bloques():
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


def _req(methode, params=None, json=None, prefer=None, table=TABLE):
    cle = str(_secret("SUPABASE_CLE"))
    h = {"apikey": cle, "Authorization": f"Bearer {cle}", "Content-Type": "application/json"}
    if prefer:
        h["Prefer"] = prefer
    base = str(_secret("SUPABASE_URL")).strip().rstrip("/")
    for fin_url in ("/rest/v1", "/rest"):      # adresse collée avec /rest/v1 : on l'enlève
        if base.endswith(fin_url):
            base = base[: -len(fin_url)].rstrip("/")
    url = base + f"/rest/v1/{table}"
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


# ----------------------------------------------------------------------------- historique des codes créés

TABLE_CREES = "codes_crees"


def enregistrer_code(code, client, debut, fin):
    """Admin : garde la trace d'un code créé (table codes_crees). Retourne None si c'est fait, sinon le problème."""
    if not base_active():
        return "base non branchée"
    try:
        r = _req("POST", json={"code": normaliser(code), "client": client or None, "debut": debut.isoformat(),
                               "fin": fin.isoformat()}, prefer="return=minimal", table=TABLE_CREES)
    except Exception as e:
        return str(e)
    if r.status_code >= 300:
        return "table codes_crees absente" if r.status_code == 404 or "codes_crees" in r.text else r.text[:200]
    return None


def codes_crees():
    """Admin : tous les codes enregistrés à leur création, du plus récent au plus ancien."""
    r = _req("GET", {"select": "*", "order": "cree_le.desc"}, table=TABLE_CREES)
    r.raise_for_status()
    return r.json()


def modifier_note(code, client):
    r = _req("PATCH", {"code": f"eq.{normaliser(code)}"}, {"client": client or None}, table=TABLE_CREES)
    r.raise_for_status()


_BLOQUES = {"t": 0.0, "codes": set()}


def codes_bloques():
    """Codes désactivés : liste CODES_BLOQUES des secrets + codes bloqués depuis la page Admin (relus toutes les 30 s)."""
    codes = {normaliser(c) for c in (_secret("CODES_BLOQUES", []) or [])}
    if base_active():
        if time.time() - _BLOQUES["t"] > 30:
            try:
                r = _req("GET", {"select": "code", "bloque": "is.true"}, table=TABLE_CREES)
                r.raise_for_status()
                _BLOQUES["codes"] = {x["code"] for x in r.json()}
            except Exception:
                pass                           # base injoignable ou table absente : on garde la dernière liste
            _BLOQUES["t"] = time.time()
        codes |= _BLOQUES["codes"]
    return codes


def fin_du_code(code):
    """Date de fin inscrite dans un code bien formé (sans vérifier s'il est bloqué ou expiré)."""
    t = normaliser(code)
    try:
        brut = base64.b32decode(t + "=" * (-len(t) % 8))
    except Exception:
        return None
    if len(brut) != 10 or not hmac.compare_digest(_signature(brut[:5]), brut[5:]):
        return None
    return ORIGINE + timedelta(days=int.from_bytes(brut[:2], "big"))


def bloquer(code, bloque=True):
    """Admin : bloque (ou débloque) un code. Le client est déconnecté en moins d'une minute."""
    fin = fin_du_code(code)
    if fin is None:
        raise ValueError("code invalide")
    r = _req("PATCH", {"code": f"eq.{normaliser(code)}"}, {"bloque": bool(bloque)},
             prefer="return=representation", table=TABLE_CREES)
    r.raise_for_status()
    if not r.json():                           # code créé avant l'historique : on l'y ajoute (date de création inconnue)
        _req("POST", json={"code": normaliser(code), "fin": fin.isoformat(), "bloque": bool(bloque), "cree_le": None},
             prefer="return=minimal", table=TABLE_CREES).raise_for_status()
    _BLOQUES["t"] = 0.0


# ----------------------------------------------------------------------------- appareils par code

TABLE_APPAREILS = "codes_appareils"


def _noter_appareil(code, ident):
    """Garde la trace de chaque appareil qui ouvre un code. `ident` = identifiant aléatoire propre au navigateur
    (gardé dans son localStorage, voir navigateur_appareil). Sans effet si la table manque."""
    if not base_active() or not code or not ident:
        return
    try:
        _req("POST", {"on_conflict": "code,appareil"},
             {"code": normaliser(code), "appareil": ident, "derniere": datetime.now(timezone.utc).isoformat()},
             prefer="resolution=merge-duplicates,return=minimal", table=TABLE_APPAREILS)
    except Exception:
        pass


def _appareils():
    r = _req("GET", {"select": "code,appareil,premiere,derniere"}, table=TABLE_APPAREILS)
    r.raise_for_status()
    return r.json()


def appareils_par_code():
    """Admin : {code: nombre d'appareils différents qui ont ouvert ce code}."""
    n = {}
    for x in _appareils():
        n[x["code"]] = n.get(x["code"], 0) + 1
    return n


def codes_suspects():
    """Admin : codes ouverts sur au moins 2 appareils différents (code sans doute partagé), non bloqués,
    du plus récent au plus ancien : [{code, appareils, premiere, derniere}]."""
    par = {}
    for x in _appareils():
        par.setdefault(x["code"], []).append(x)
    bloques = codes_bloques()
    res = [{"code": c, "appareils": len(L), "premiere": min(str(a.get("premiere") or "") for a in L),
            "derniere": max(str(a.get("derniere") or "") for a in L)}
           for c, L in par.items() if len(L) >= 2 and c not in bloques]
    return sorted(res, key=lambda d: d["derniere"], reverse=True)


def ignorer_alerte(code):
    """Admin : « c'est normal » (ex. le client a changé de téléphone) : on oublie les appareils déjà vus pour ce code.
    Une nouvelle alerte viendra si un autre appareil l'ouvre encore."""
    _req("DELETE", {"code": f"eq.{normaliser(code)}"}, table=TABLE_APPAREILS).raise_for_status()


def connectes_par_code():
    """Admin : {code: nombre de sessions actives en ce moment (activité il y a moins de 5 min)}."""
    S = _sessions()
    maintenant = time.time()
    n = {}
    with S["verrou"]:
        for e in S["d"].values():
            c = e.get("code_vu")
            if c and maintenant - e["t"] <= INACTIVITE_MAX:
                n[c] = n.get(c, 0) + 1
    return n


def formater(code):
    """Code normalisé (sans tirets) -> forme lisible ABCD-EFGH-..."""
    t = normaliser(code)
    return "-".join(t[i:i + 4] for i in range(0, len(t), 4))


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
        if not ligne:                          # jeton renouvelé : le code a été retapé sur un autre appareil
            if s.get("memo"):
                _retenir(None)
            return _sortir("Ton accès Premium a été ouvert sur un autre appareil : cet appareil est déconnecté. "
                           "Remets ton code pour l'utiliser ici.")
        fin, err = verifier(ligne["code"])
        if err:
            return _sortir(err)
        sid = _id_session()
        if ligne.get("session") != sid:
            if s.get("jeton_ok"):              # j'étais connecté, quelqu'un a ouvert l'accès ailleurs
                if s.get("memo"):
                    _retenir(None)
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


def activer(texte, souvenir=False):
    """Retourne (ok, message). Le mot de passe admin ouvre le mode administrateur.
    souvenir=True : cet appareil sera reconnu et reconnecté automatiquement (voir en haut du fichier)."""
    s = st.session_state
    if est_admin_mdp(texte):
        s["admin"] = True
        _retenir(_cle_admin() if souvenir else None)
        return True, "Mode administrateur activé."
    fin, err = verifier(texte)
    if err:
        return False, err
    code = normaliser(texte)
    cle = None
    if base_active():
        if souvenir:
            secret = _alea.token_urlsafe(24)
            cle, jeton = "b." + secret, _hacher(secret)
        else:
            jeton = _alea.token_urlsafe(16)
        try:
            r = _req("POST", json={"code": code, "jeton": jeton, "session": _id_session(), "fin": fin.isoformat()},
                     prefer="return=minimal")
        except Exception:
            return False, "Activation impossible pour le moment. Réessaie dans quelques minutes."
        if r.status_code == 409:               # code déjà activé : son propriétaire se reconnecte.
            try:                               # Nouveau jeton : les autres appareils sont déconnectés et oubliés.
                _req("PATCH", {"code": f"eq.{code}"},
                     {"jeton": jeton, "session": _id_session(),
                      "active_le": datetime.now(timezone.utc).isoformat()}).raise_for_status()
            except Exception:
                return False, "Connexion impossible pour le moment. Réessaie dans quelques minutes."
        elif r.status_code >= 300:
            return False, "Activation impossible pour le moment. Réessaie dans quelques minutes."
        s.update(jeton=jeton, jeton_ok=True, verif_t=time.time(), code_premium=code, fin_premium=fin)
    else:
        s["code_premium"], s["fin_premium"] = code, fin
        if souvenir:
            cle = f"c.{code}.{_signer('code|' + code)}"
    _retenir(cle)
    return True, f"Premium activé jusqu'au {fin:%d/%m/%Y}. Bon match !"


def desactiver():
    _sortir()


def deconnecter():
    """Bouton « Se déconnecter » : ferme l'accès sur cet appareil et l'oublie (il faudra retaper le code)."""
    s = st.session_state
    jeton = s.get("jeton")
    if base_active() and jeton and s.get("jeton_ok"):
        try:                                   # nouveau jeton : la clé mémorisée de cet appareil ne sert plus
            _req("PATCH", {"jeton": f"eq.{jeton}"}, {"jeton": _alea.token_urlsafe(16)}).raise_for_status()
        except Exception:
            pass
    _sortir()
    s.pop("admin", None)
    _retenir(None)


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
    st.page_link("vues/tarifs.py", label="Passer en Premium ou entrer mon code", icon=":material/workspace_premium:",
                 width="stretch")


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
            "code": None if base_active() else s.get("code_premium"), "memo": s.get("memo"),
            "code_vu": s.get("code_premium") if s.get("fin_premium") else None}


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
                if (e.get("admin") or e.get("jeton") or e.get("code")) and not e.get("memo"):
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
                if e.get("memo"):
                    s["memo"] = e["memo"]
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
        if s.get("memo"):                      # appareil mémorisé : pas de limite d'inactivité
            S["d"][tok] = {**_etat(s), "t": time.time(), "nav": _navigateur()}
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


# ----------------------------------------------------------------------------- se souvenir de moi

MEMO = "ap_appareil"           # nom du cookie et de l'entrée localStorage


def _hacher(x):
    return hashlib.sha256(str(x).encode()).hexdigest()


def _signer(texte):
    return hmac.new(str(_secret("CODE_SECRET")).encode(), ("memo|" + texte).encode(), hashlib.sha256).hexdigest()[:32]


def _cle_admin():
    """Clé d'appareil de l'administrateur : signée avec le mot de passe admin (le changer oublie les appareils)."""
    n = _alea.token_urlsafe(9)
    return f"a.{n}.{_signer('admin|' + n + '|' + str(_secret('ADMIN_MOT_DE_PASSE')))}"


def _retenir(cle):
    """Demande au navigateur de garder (cle) ou d'oublier (None) la clé de cet appareil."""
    s = st.session_state
    s["memo"] = cle
    s.pop("memo_ecrire", None)
    s.pop("memo_effacer", None)
    if cle:
        s["memo_ecrire"] = s["memo_essaye"] = cle
    else:
        s["memo_effacer"] = True


def _reprendre(cle):
    """Reconnexion par la clé de l'appareil. Retourne 'ok', 'invalide' (à oublier) ou 'attente' (réessayer)."""
    s = st.session_state
    try:
        genre, reste = cle.split(".", 1)
    except ValueError:
        return "invalide"
    if genre == "a":
        n, _, sig = reste.partition(".")
        mdp = _secret("ADMIN_MOT_DE_PASSE")
        if not mdp or not _secret("CODE_SECRET") or not hmac.compare_digest(sig, _signer(f"admin|{n}|{mdp}")):
            return "invalide"
        s["admin"] = True
    elif genre == "b":
        if not base_active():
            return "attente"
        jeton = _hacher(reste)
        try:
            ligne = _ligne_par_jeton(jeton)
        except Exception:
            return "attente"
        if not ligne:
            return "invalide"              # code retapé ailleurs depuis, ou déconnexion
        fin, err = verifier(ligne["code"])
        if err:
            return "invalide"
        try:
            _prendre_la_main(jeton)        # cet appareil redevient l'appareil actif
        except Exception:
            return "attente"
        s.update(jeton=jeton, jeton_ok=True, verif_t=time.time(), code_premium=ligne["code"], fin_premium=fin)
    elif genre == "c":
        code, _, sig = reste.partition(".")
        if not _secret("CODE_SECRET") or not hmac.compare_digest(sig, _signer("code|" + code)):
            return "invalide"
        fin, err = verifier(code)
        if err:
            return "invalide"
        s["code_premium"], s["fin_premium"] = code, fin
    else:
        return "invalide"
    s["memo"] = cle
    s["majeur"] = True
    return "ok"


_JS_MEMO = """
export default function(component) {
    const { data, setStateValue } = component;
    const K = 'ap_appareil';
    const cookie = (v) => {
        let c = v ? K + '=' + encodeURIComponent(v) + '; max-age=31536000' : K + '=; max-age=0';
        c += '; path=/; SameSite=Lax';
        try { if (window.top.location.protocol === 'https:') c += '; Secure'; }
        catch (e) { if (location.protocol === 'https:') c += '; Secure'; }
        try { document.cookie = c; } catch (e) {}
        try { window.parent.document.cookie = c; } catch (e) {}
    };
    if (data && data.ecrire) {
        try { localStorage.setItem(K, data.ecrire); } catch (e) {}
        cookie(data.ecrire);
    } else if (data && data.effacer) {
        try { localStorage.removeItem(K); } catch (e) {}
        cookie('');
    }
    let v = '';
    try { v = localStorage.getItem(K) || ''; } catch (e) {}
    if (!v) {
        const m = document.cookie.match(/(?:^|; )ap_appareil=([^;]*)/);
        v = m ? decodeURIComponent(m[1]) : '';
    }
    v = v || '-';
    let id = '';
    try {
        id = localStorage.getItem('ap_id') || '';
        if (!id) {
            id = 'i.' + Array.from(crypto.getRandomValues(new Uint8Array(12)), b => b.toString(16).padStart(2, '0')).join('');
            localStorage.setItem('ap_id', id);
        }
    } catch (e) { id = ''; }
    if (id && window.__apId !== id) {
        window.__apId = id;
        setStateValue('ident', id);
    }
    if (window.__apMemo !== v) {
        window.__apMemo = v;
        setStateValue('appareil', v);
    }
}
"""
_memo_comp = globals().get("_memo_comp")
if _memo_comp is None:
    try:
        _memo_comp = st.components.v2.component("agent_parieur.appareil", js=_JS_MEMO)
    except Exception:                          # Streamlit trop ancien : seul le cookie sert
        _memo_comp = None


def appareil():
    """Début de chaque affichage (app.py) : si cet appareil est mémorisé, reconnecte automatiquement.
    La clé vient du navigateur (lue par navigateur_appareil) ou, au premier affichage, du cookie."""
    s = st.session_state
    v = s.get("_memo_v")
    if v is None:                              # navigateur pas encore lu : cookie envoyé avec la page
        try:
            v = st.context.cookies.get(MEMO)
        except Exception:
            v = None
    cle = v if v and v != "-" else None
    if not cle or s.get("memo_effacer") or premium() or cle == s.get("memo_essaye"):
        return
    s["memo_essaye"] = cle
    etat = _reprendre(cle)
    if etat == "ok":
        s.pop("message_acces", None)
    elif etat == "invalide":
        _retenir(None)
        s.pop("memo_essaye", None)
    else:
        s.pop("memo_essaye", None)             # base injoignable : nouvel essai au prochain affichage


def navigateur_appareil():
    """Fin de chaque affichage (après la navigation, sinon la page demandée est perdue) : lit et écrit la clé
    de cet appareil dans le navigateur (localStorage + cookie). Relance l'affichage si une reconnexion est possible."""
    s = st.session_state
    if _memo_comp is None:
        return
    data = {"ecrire": s["memo_ecrire"]} if s.get("memo_ecrire") else ({"effacer": 1} if s.get("memo_effacer") else None)
    try:
        with st.container(height=1, border=False):
            r = _memo_comp(data=data, key="ap_memo", on_appareil_change=lambda: None, on_ident_change=lambda: None)
        v = getattr(r, "appareil", None)
        ident = getattr(r, "ident", None)
    except Exception:
        return
    code = s.get("code_premium")
    if ident and code and s.get("fin_premium") and s.get("_appareil_note") != (code, ident):
        s["_appareil_note"] = (code, ident)     # une fois par visite : cet appareil a ouvert ce code
        _noter_appareil(code, ident)
    if v is None:
        return
    if data:                                   # écriture confirmée par le navigateur
        if data.get("ecrire") and v == data["ecrire"]:
            s.pop("memo_ecrire", None)
        if data.get("effacer") and v == "-":
            s.pop("memo_effacer", None)
    ancien, s["_memo_v"] = s.get("_memo_v"), v
    if v != ancien and v != "-" and not premium() and v != s.get("memo_essaye") and not s.get("memo_effacer"):
        st.rerun()
