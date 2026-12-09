"""Matchs du jour et scores en direct, toutes compétitions (API publique d'ESPN, gratuite et sans clé).

L'API d'ESPN ne donne qu'une compétition et un jour par requête : on interroge chaque compétition suivie,
en parallèle, pour le jour voulu. Les résultats sont gardés 30 s quand des matchs peuvent être en cours,
plus longtemps pour les jours passés ou futurs.
"""
import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

ESPN = "https://site.api.espn.com/apis/site/v2/sports/soccer"
ESPN_SECOURS = "https://site.web.api.espn.com/apis/site/v2/sports/soccer"

# identifiant ESPN -> (nom affiché, ordre d'affichage, groupe de diffuseurs)
COMPETITIONS = {
    "uefa.champions": ("Europe · Ligue des champions", "ldc"),
    "uefa.europa": ("Europe · Europa League", "uefa"),
    "uefa.europa.conf": ("Europe · Conference League", "uefa"),
    "caf.champions": ("Afrique · Ligue des champions CAF", "caf"),
    "caf.confed": ("Afrique · Coupe de la Confédération CAF", "caf"),
    "caf.nations": ("Afrique · Coupe d'Afrique des nations", "can"),
    "fifa.worldq.caf": ("Afrique · Qualif. Coupe du monde", "selections"),
    "caf.nations_qual": ("Afrique · Qualif. CAN", "can"),
    "fifa.world": ("Monde · Coupe du monde", "mondial"),
    "fifa.cwc": ("Monde · Coupe du monde des clubs", "selections"),
    "fifa.friendly": ("Monde · Matchs amicaux", "selections"),
    "uefa.nations": ("Europe · Ligue des nations", "selections"),
    "eng.1": ("Angleterre · Premier League", "pl"),
    "esp.1": ("Espagne · LaLiga", "liga"),
    "ita.1": ("Italie · Serie A", "seriea"),
    "ger.1": ("Allemagne · Bundesliga", "bundesliga"),
    "fra.1": ("France · Ligue 1", "ligue1"),
    "por.1": ("Portugal · Liga", None),
    "ned.1": ("Pays-Bas · Eredivisie", None),
    "bel.1": ("Belgique · Pro League", None),
    "tur.1": ("Turquie · Süper Lig", None),
    "sco.1": ("Écosse · Premiership", None),
    "gre.1": ("Grèce · Super League", None),
    "ksa.1": ("Arabie saoudite · Saudi Pro League", None),
    "eng.2": ("Angleterre · Championship", None),
    "esp.2": ("Espagne · Segunda", "liga"),
    "ita.2": ("Italie · Serie B", None),
    "ger.2": ("Allemagne · 2. Bundesliga", None),
    "fra.2": ("France · Ligue 2", None),
    "eng.fa": ("Angleterre · FA Cup", None),
    "eng.league_cup": ("Angleterre · Coupe de la Ligue", None),
    "esp.copa_del_rey": ("Espagne · Coupe du Roi", None),
    "ita.coppa_italia": ("Italie · Coupe d'Italie", None),
    "ger.dfb_pokal": ("Allemagne · Coupe d'Allemagne", None),
    "fra.coupe_de_france": ("France · Coupe de France", "cdf"),
    "usa.1": ("États-Unis · MLS", None),
    "mex.1": ("Mexique · Liga MX", None),
    "bra.1": ("Brésil · Série A", None),
    "arg.1": ("Argentine · Liga Profesional", None),
}
TARDIFS = {"usa.1", "mex.1", "bra.1", "arg.1", "fifa.friendly", "fifa.world", "fifa.cwc"}
ORDRE = {slug: i for i, slug in enumerate(COMPETITIONS)}

# Où regarder LÉGALEMENT en Afrique francophone (Côte d'Ivoire). Sources : grilles de droits publiées
# (Live Soccer TV, presse spécialisée, décembre 2026). Les droits changent : à revérifier chaque saison.
CANAL = "Canal+ Afrique (décodeur ou appli myCANAL)"
NWTV = "New World TV (décodeur ou appli New World TV)"
DIFFUSEURS = {
    "ldc": [CANAL + " : la grande affiche du mercredi et la finale", NWTV + " : les autres matchs"],
    "uefa": [NWTV],
    "pl": [CANAL],
    "liga": [CANAL, NWTV],
    "seriea": [NWTV],
    "bundesliga": [CANAL, NWTV],
    "ligue1": [CANAL],
    "caf": [CANAL],
    "can": [CANAL, "la télévision nationale (RTI en Côte d'Ivoire) pour certains matchs"],
    "mondial": [NWTV, "RTI (matchs cédés par New World TV)"],
    "cdf": [NWTV],
    "selections": ["la télévision nationale ou les chaînes sport du pays (à vérifier selon le match)"],
}
LIENS_OFFICIELS = {
    "ldc": ("Diffuseurs officiels UEFA", "https://fr.uefa.com/uefachampionsleague/news/0253-0d82038c2222-b314a8a981a5-1000--ou-voir-la-champions-league-les-diffuseurs-et-chaines-tv-et/"),
}
SITE_CANAL = "https://www.canalplus-afrique.com"

ETAT = {"erreurs": {}}


def _get(url, timeout=10):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _telecharger(slug, jour):
    url = f"{ESPN}/{slug}/scoreboard?dates={jour:%Y%m%d}"
    for u in (url, url.replace(ESPN, ESPN_SECOURS)):
        try:
            data = _get(u)
            ETAT["erreurs"].pop(slug, None)
            return data
        except Exception as e:  # compétition inconnue ou ESPN injoignable : on passe
            ETAT["erreurs"][slug] = f"{type(e).__name__}: {e}"
    return None


def _num(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return None


def _evenements(comp, ids):
    """Buts et cartons rouges (quand ESPN les publie)."""
    out = []
    for d in comp.get("details") or []:
        try:
            typ = (d.get("type") or {}).get("text", "")
            but = bool(d.get("scoringPlay"))
            rouge = bool(d.get("redCard"))
            if d.get("shootout") or not (but or rouge):
                continue
            joueurs = [a.get("displayName") or a.get("shortName") for a in d.get("athletesInvolved") or []]
            out.append({"min": (d.get("clock") or {}).get("displayValue", ""),
                        "cote": ids.get(str((d.get("team") or {}).get("id")), ""),
                        "type": "rouge" if rouge else "but",
                        "joueur": joueurs[0] if joueurs else "",
                        "note": "pén." if d.get("penaltyKick") else ("c.s.c." if d.get("ownGoal") or "Own" in typ else "")})
        except Exception:
            continue
    return out


def _lire(slug, data):
    out = []
    for ev in (data or {}).get("events", []):
        try:
            comp = ev["competitions"][0]
            eqs = {c["homeAway"]: c for c in comp["competitors"]}
            dom, ext = eqs["home"], eqs["away"]
            utc = datetime.strptime(ev["date"][:16], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
        except (KeyError, IndexError, ValueError, TypeError):
            continue
        st = (comp.get("status") or ev.get("status") or {})
        typ = st.get("type") or {}
        nom = typ.get("name", "")
        etat = typ.get("state", "pre")  # pre / in / post
        if nom in ("STATUS_POSTPONED", "STATUS_CANCELED", "STATUS_ABANDONED", "STATUS_SUSPENDED", "STATUS_DELAYED"):
            etat = "annule"
        ids = {str(dom.get("id")): "dom", str(ext.get("id")): "ext"}
        tab = lambda c: c.get("shootoutScore")  # noqa: E731
        out.append({
            "id": str(ev.get("id")), "slug": slug, "utc": utc, "etat": etat, "statut": nom,
            "detail": typ.get("shortDetail") or typ.get("detail") or "", "horloge": st.get("displayClock", ""),
            "dom": dom["team"].get("displayName") or dom["team"].get("name", "?"),
            "ext": ext["team"].get("displayName") or ext["team"].get("name", "?"),
            "logo_dom": dom["team"].get("logo", ""), "logo_ext": ext["team"].get("logo", ""),
            "bd": _num(dom.get("score")) if etat in ("in", "post") else None,
            "be": _num(ext.get("score")) if etat in ("in", "post") else None,
            "tab": (_num(tab(dom)), _num(tab(ext))) if tab(dom) is not None else None,
            "gagnant": "dom" if dom.get("winner") else ("ext" if ext.get("winner") else None),
            "evts": _evenements(comp, ids),
            "lieu": ((comp.get("venue") or {}).get("fullName") or ""),
        })
    return out


def matchs_du_jour(jour, fuseau="Africa/Abidjan"):
    """Tous les matchs suivis qui ont lieu le jour `jour` (date locale du fuseau donné)."""
    tz = ZoneInfo(fuseau)
    # ESPN range les matchs par jour à l'heure de New York. Le jour local peut donc chevaucher deux jours
    # ESPN : on prend tout le jour principal, et l'autre jour seulement pour les compétitions qui jouent tard
    # (Amériques, sélections). Puis on ne garde que les matchs du jour local.
    ny = ZoneInfo("America/New_York")
    debut = datetime.combine(jour, datetime.min.time(), tz)
    jours_espn = {(debut + timedelta(hours=h)).astimezone(ny).date() for h in (0, 12, 23.99)}
    principal = (debut + timedelta(hours=12)).astimezone(ny).date()
    taches = [(s, j) for j in sorted(jours_espn) for s in COMPETITIONS if j == principal or s in TARDIFS]
    with ThreadPoolExecutor(max_workers=16) as ex:
        lots = list(ex.map(lambda t: _lire(t[0], _telecharger(*t)), taches))
    vus, out = set(), []
    for lot in lots:
        for m in lot:
            if m["id"] in vus or m["utc"].astimezone(tz).date() != jour:
                continue
            vus.add(m["id"])
            m["local"] = m["utc"].astimezone(tz)
            out.append(m)
    out.sort(key=lambda m: (ORDRE.get(m["slug"], 99), m["utc"], m["dom"]))
    return out


def minute(m):
    """Texte court de l'état du match : 67', MT, Terminé, 20:45..."""
    if m["etat"] == "pre":
        return f"{m['local']:%H:%M}"
    if m["etat"] == "annule":
        return {"STATUS_POSTPONED": "Reporté", "STATUS_SUSPENDED": "Suspendu",
                "STATUS_DELAYED": "Retardé"}.get(m["statut"], "Annulé")
    if m["etat"] == "post":
        d = m["detail"].upper()
        return "T.a.b." if m["tab"] else ("Prol." if "AET" in d else "Terminé")
    if m["statut"] == "STATUS_HALFTIME" or m["detail"].upper() in ("HT", "HALFTIME"):
        return "MT"
    return m["horloge"] or m["detail"] or "En cours"


def diffuseurs(slug):
    return DIFFUSEURS.get(COMPETITIONS.get(slug, ("", None))[1], [])
