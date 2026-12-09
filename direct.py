"""Matchs du jour et scores en direct, toutes compétitions (API publique d'ESPN, gratuite et sans clé).

L'API d'ESPN ne donne qu'une compétition et un jour par requête : on interroge chaque compétition suivie,
en parallèle, pour le jour voulu. Les résultats sont gardés 30 s quand des matchs peuvent être en cours,
plus longtemps pour les jours passés ou futurs.
"""
import json
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

ESPN = "https://site.api.espn.com/apis/site/v2/sports/soccer"
ESPN_SECOURS = "https://site.web.api.espn.com/apis/site/v2/sports/soccer"

# Compétitions principales, dans l'ordre d'affichage : identifiant ESPN -> (nom affiché, groupe de diffuseurs)
PRINCIPALES = {
    "uefa.champions": ("Europe · Ligue des champions", "ldc"),
    "uefa.europa": ("Europe · Europa League", "uefa"),
    "uefa.europa.conf": ("Europe · Conference League", "uefa"),
    "caf.champions": ("Afrique · Ligue des champions CAF", "caf"),
    "caf.confed": ("Afrique · Coupe de la Confédération CAF", "caf"),
    "caf.nations": ("Afrique · Coupe d'Afrique des nations", "can"),
    "caf.nations_qual": ("Afrique · Qualif. CAN", "can"),
    "fifa.worldq.caf": ("Afrique · Qualif. Coupe du monde", "selections"),
    "caf.championship": ("Afrique · CHAN", "can"),
    "fifa.world": ("Monde · Coupe du monde", "mondial"),
    "fifa.cwc": ("Monde · Coupe du monde des clubs", "selections"),
    "fifa.intercontinental_cup": ("Monde · Coupe intercontinentale", None),
    "fifa.friendly": ("Monde · Matchs amicaux", "selections"),
    "uefa.nations": ("Europe · Ligue des nations", "selections"),
    "uefa.euro": ("Europe · Euro", None),
    "uefa.euroq": ("Europe · Qualif. Euro", None),
    "fifa.worldq.uefa": ("Europe · Qualif. Coupe du monde", None),
    "uefa.super_cup": ("Europe · Supercoupe d'Europe", None),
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
    "aut.1": ("Autriche · Bundesliga", None),
    "rus.1": ("Russie · Premier League", None),
    "den.1": ("Danemark · Superliga", None),
    "swe.1": ("Suède · Allsvenskan", None),
    "nor.1": ("Norvège · Eliteserien", None),
    "ksa.1": ("Arabie saoudite · Saudi Pro League", None),
    "rsa.1": ("Afrique du Sud · Premiership", None),
    "eng.2": ("Angleterre · Championship", None),
    "esp.2": ("Espagne · Segunda", "liga"),
    "ita.2": ("Italie · Serie B", None),
    "ger.2": ("Allemagne · 2. Bundesliga", None),
    "fra.2": ("France · Ligue 2", None),
    "eng.3": ("Angleterre · League One", None),
    "eng.4": ("Angleterre · League Two", None),
    "eng.5": ("Angleterre · National League", None),
    "sco.2": ("Écosse · Championship", None),
    "ned.2": ("Pays-Bas · Eerste Divisie", None),
    "eng.fa": ("Angleterre · FA Cup", None),
    "eng.league_cup": ("Angleterre · Coupe de la Ligue", None),
    "esp.copa_del_rey": ("Espagne · Coupe du Roi", None),
    "ita.coppa_italia": ("Italie · Coupe d'Italie", None),
    "ger.dfb_pokal": ("Allemagne · Coupe d'Allemagne", None),
    "fra.coupe_de_france": ("France · Coupe de France", "cdf"),
    "por.taca.portugal": ("Portugal · Coupe du Portugal", None),
    "ned.cup": ("Pays-Bas · Coupe des Pays-Bas", None),
    "conmebol.libertadores": ("Amérique du Sud · Copa Libertadores", None),
    "conmebol.sudamericana": ("Amérique du Sud · Copa Sudamericana", None),
    "bra.1": ("Brésil · Série A", None),
    "arg.1": ("Argentine · Liga Profesional", None),
    "usa.1": ("États-Unis · MLS", None),
    "mex.1": ("Mexique · Liga MX", None),
    "jpn.1": ("Japon · J1 League", None),
    "chn.1": ("Chine · Super League", None),
    "aus.1": ("Australie · A-League", None),
    "afc.champions": ("Asie · Ligue des champions AFC", None),
}
# Toutes les compétitions de football publiées par ESPN (liste officielle de l'API, décembre 2026) :
# les principales d'abord, les autres ensuite avec le nom donné par ESPN.
TOUTES = """fifa.world,fifa.wwc,uefa.champions,eng.1,esp.1,usa.1,usa.nwsl,uefa.europa,uefa.europa.conf,eng.league_cup,concacaf.nations.league,uefa.nations,ger.1,ita.1,mex.1,fifa.friendly,concacaf.leagues.cup,campeones.cup,usa.nwsl.cup,fifa.shebelieves,uefa.wchampions,fifa.w.champions_cup,eng.w.1,fra.1,eng.fa,esp.copa_del_rey,ger.dfb_pokal,ita.coppa_italia,fra.coupe_de_france,ned.1,esp.super_cup,ita.super_cup,fra.super_cup,ger.playoff.relegation,ger.super_cup,eng.2,eng.charity,eng.w.promotion.relegation,concacaf.womens.championship,fifa.wworldq.uefa,fifa.friendly.w,usa.open,conmebol.libertadores,concacaf.champions,fifa.worldq.uefa,fifa.wcq.ply,fifa.worldq.concacaf,fifa.worldq.afc,fifa.worldq.caf,fifa.worldq.conmebol,fifa.worldq.ofc,fifa.wwcq.ply,uefa.w.nations,usa.w.usl.1,uefa.champions_qual,uefa.wchampions_qual,eng.w.fa,eng.w.league_cup,esp.w.1,esp.copa_de_la_reina,fra.w.1,ned.cup,sco.1,sco.tennents,sco.cis,aus.1,aus.w.1,ksa.1,ksa.kings.cup,por.1,por.taca.portugal,tur.1,caf.nations,afc.champions,caf.nations_qual,afc.cup,fifa.cwc,fifa.olympics,fifa.w.olympics,concacaf.gold,concacaf.gold_qual,concacaf.w.gold,concacaf.confederations_playoff,concacaf.w.champions_cup,uefa.euro,uefa.euroq,uefa.weuro,uefa.euro_u21,uefa.super_cup,conmebol.america,conmebol.america.femenina,usa.usl.1,usa.usl.l1,usa.usl.l1.cup,mex.2,mex.w.1,global.finalissima,global.u20.intercontinental_cup,global.w.finalissima,fifa.world.u20,afc.asian.cup,afc.w.asian.cup,afc.cupq,aff.championship,caf.w.nations,caf.championship,can.w.nsl,uefa.europa_qual,uefa.europa.conf_qual,uefa.w.europa,fifa.intercontinental_cup,afc.champions_qual,afc.cup_qual,club.friendly,nonfifa,rus.1,rus.1.promotion.relegation,bel.1,bel.promotion.relegation,esp.2,ger.2,ita.2,fra.1.promotion.relegation,fra.2,por.1.promotion.relegation,aut.1,gre.1,chn.1,global.club_challenge,ned.supercup,global.pinatar_cup,friendly.emirates_cup,esp.joan_gamper,jpn.world_challenge,global.arnold.clark_cup,fifa.conmebol.olympicsq,fifa.concacaf.olympicsq,fifa.w.concacaf.olympicsq,fifa.world.u17,fifa.wworld.u17,uefa.euro_u21_qual,uefa.euro.u19,fifa.friendly_u21,ger.2.promotion.relegation,eng.trophy,eng.3,eng.4,eng.5,eng.fa_qual,sco.1.promotion.relegation,sco.2,sco.2.promotion.relegation,sco.challenge,sco.tennents_qual,ned.playoff.relegation,ned.2,ned.3.promotion.relegation,ned.w.knvb_cup,ned.w.1,swe.1,swe.1.promotion.relegation,den.1,nor.1.promotion.relegation,nor.1,conmebol.sudamericana,conmebol.recopa,arg.1,arg.copa,arg.copa_de_la_superliga,arg.trofeo_de_la_campeones,arg.2,arg.supercopa,arg.supercopa.internacional,arg.3,bra.supercopa_do_brazil,bra.1,bra.2,bra.copa_do_brazil,bra.camp.carioca,bra.camp.paulista,bra.camp.gaucho,bra.camp.mineiro,chi.super_cup,chi.1,chi.1.promotion.relegation,chi.copa_chi,uru.1,uru.2,col.superliga,col.1,col.copa,per.1,par.1,par.1.supercopa,ecu.1,ven.1,bol.ply.rel,bol.copa,bol.1,jpn.1,mex.campeon,concacaf.central.american.cup,concacaf.champions_cup,concacaf.u23,hon.1,crc.1,gua.1,slv.1,fifa.intercontinental.cup,afc.saff.championship,chn.1.promotion.relegation,ind.1,ind.2,global.gulf_cup,caf.cosafa,caf.champions,caf.confed,rsa.1,usa.ncaa.m.1,usa.ncaa.w.1""".split(",")
COMPETITIONS = {**{s: v for s, v in PRINCIPALES.items()}, **{s: (None, None) for s in TOUTES if s not in PRINCIPALES}}
# compétitions qui jouent parfois après minuit (heure d'Abidjan) : Amériques, sélections, amicaux
TARDIFS = {s for s in COMPETITIONS if s.split(".")[0] in {
    "usa", "mex", "bra", "arg", "chi", "col", "per", "par", "ecu", "ven", "bol", "uru", "crc", "hon", "gua", "slv",
    "can", "conmebol", "concacaf", "campeones", "fifa", "global", "club", "nonfifa"}}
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

ETAT = globals().get("ETAT") or {"erreurs": {}}
# Cache par (compétition, jour ESPN) -> (expire_a, données). Gardé lors d'un rechargement du module.
_CACHE = globals().get("_CACHE") or {}
NOMS = globals().get("NOMS") or {}       # nom donné par ESPN aux compétitions hors PRINCIPALES


def _get(url, timeout=10):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _api(chemin):
    url = f"{ESPN}/{chemin}"
    err = None
    for u in (url, url.replace(ESPN, ESPN_SECOURS)):
        try:
            return _get(u), None
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):         # compétition inconnue : inutile d'insister
                return {}, None
            err = f"{type(e).__name__}: {e}"
        except Exception as e:
            err = f"{type(e).__name__}: {e}"
    return None, err


def _duree_cache(matchs, jour):
    """Durée de validité (s) selon ce qu'il reste à jouer : 30 s s'il y a un match en cours ou proche."""
    maintenant = datetime.now(timezone.utc)
    if not matchs:
        return 6 * 3600 if jour >= maintenant.date() - timedelta(days=1) else 24 * 3600
    if all(m["etat"] in ("post", "annule") for m in matchs):
        return 24 * 3600
    for m in matchs:
        if m["etat"] == "in" or (m["etat"] == "pre" and m["utc"] - maintenant < timedelta(minutes=20)):
            return 30
    prochain = min(m["utc"] for m in matchs if m["etat"] == "pre")
    return max(60, min(1800, (prochain - maintenant).total_seconds() - 900))


def _telecharger(slug, jour):
    cle = (slug, jour)
    c = _CACHE.get(cle)
    if c and c[0] > time.time():
        return c[1]
    data, err = _api(f"{slug}/scoreboard?dates={jour:%Y%m%d}")
    if data is None:
        ETAT["erreurs"][slug] = err
        return c[1] if c else []           # ESPN injoignable : ancienne copie
    ETAT["erreurs"].pop(slug, None)
    try:
        nom = (data.get("leagues") or [{}])[0].get("name")
        if nom:
            NOMS[slug] = nom
    except Exception:
        pass
    matchs = _lire(slug, data)
    _CACHE[cle] = (time.time() + _duree_cache(matchs, jour), matchs)
    if len(_CACHE) > 20000:
        for k in [k for k, v in _CACHE.items() if v[0] < time.time()]:
            del _CACHE[k]
    return matchs


def nom_competition(slug):
    nom = COMPETITIONS.get(slug, (None, None))[0]
    return nom or NOMS.get(slug) or slug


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
            "id_dom": str(dom["team"].get("id") or dom.get("id") or ""), "id_ext": str(ext["team"].get("id") or ext.get("id") or ""),
            "bd": _num(dom.get("score")) if etat in ("in", "post") else None,
            "be": _num(ext.get("score")) if etat in ("in", "post") else None,
            "tab": (_num(tab(dom)), _num(tab(ext))) if tab(dom) is not None else None,
            "gagnant": "dom" if dom.get("winner") else ("ext" if ext.get("winner") else None),
            "evts": _evenements(comp, ids),
            "lieu": ((comp.get("venue") or {}).get("fullName") or ""),
        })
    return out


def _taches(jour, fuseau, slugs=None):
    tz = ZoneInfo(fuseau)
    ny = ZoneInfo("America/New_York")
    debut = datetime.combine(jour, datetime.min.time(), tz)
    jours_espn = {(debut + timedelta(hours=h)).astimezone(ny).date() for h in (0, 12, 23.99)}
    principal = (debut + timedelta(hours=12)).astimezone(ny).date()
    return [(s, j) for j in sorted(jours_espn) for s in (slugs or COMPETITIONS) if j == principal or s in TARDIFS]


def en_cache(jour, fuseau="Africa/Abidjan"):
    """Vrai si toutes les compétitions de ce jour sont déjà en mémoire (affichage immédiat)."""
    t = time.time()
    return all((c := _CACHE.get(k)) and c[0] > t for k in _taches(jour, fuseau))


def matchs_du_jour(jour, fuseau="Africa/Abidjan", slugs=None):
    """Tous les matchs suivis qui ont lieu le jour `jour` (date locale du fuseau donné).
    `slugs` : limiter à certaines compétitions (ex. PRINCIPALES pour un premier affichage rapide)."""
    tz = ZoneInfo(fuseau)
    # ESPN range les matchs par jour à l'heure de New York. Le jour local peut donc chevaucher deux jours
    # ESPN : on prend tout le jour principal, et l'autre jour seulement pour les compétitions qui jouent tard
    # (Amériques, sélections). Puis on ne garde que les matchs du jour local.
    tz = ZoneInfo(fuseau)
    taches = _taches(jour, fuseau, slugs)
    with ThreadPoolExecutor(max_workers=24) as ex:
        lots = list(ex.map(lambda t: _telecharger(*t), taches))
    vus, out = set(), []
    for lot in lots:
        for m in lot:
            if m["id"] in vus or m["utc"].astimezone(tz).date() != jour:
                continue
            vus.add(m["id"])
            out.append(dict(m, local=m["utc"].astimezone(tz)))
    out.sort(key=lambda m: (ORDRE.get(m["slug"], 999), m["utc"], m["dom"]))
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


# ----------------------------------------------------------------------------- fiche d'un match

STATS = [  # nom ESPN -> libellé, en pourcentage ?
    ("possessionPct", "Possession", "pct"), ("totalShots", "Tirs", None), ("shotsOnTarget", "Tirs cadrés", None),
    ("blockedShots", "Tirs contrés", None), ("wonCorners", "Corners", None), ("offsides", "Hors-jeu", None),
    ("foulsCommitted", "Fautes", None), ("yellowCards", "Cartons jaunes", None), ("redCards", "Cartons rouges", None),
    ("saves", "Arrêts du gardien", None), ("totalPasses", "Passes", None), ("passPct", "Passes réussies", "ratio"),
    ("totalCrosses", "Centres", None), ("totalTackles", "Tacles", None), ("interceptions", "Interceptions", None),
    ("totalClearance", "Dégagements", None),
]
TYPES_EVT = {"goal": "⚽", "penalty": "⚽", "own": "⚽", "yellow": "🟨", "red": "🟥", "substitution": "🔁"}
_FICHES = globals().get("_FICHES") or {}


def _val(x):
    try:
        return float(str(x).replace("%", ""))
    except (TypeError, ValueError):
        return None


def fiche(slug, event_id, en_cours=False):
    """Statistiques, faits de match, compositions et forme des deux équipes (dict, ou None si indisponible)."""
    cle = (slug, str(event_id))
    c = _FICHES.get(cle)
    if c and c[0] > time.time():
        return c[1]
    data, _ = _api(f"{slug}/summary?event={event_id}")
    if not data:
        return c[1] if c else None
    f = {"stats": [], "evts": [], "compos": {}, "forme": {}, "info": {}}
    camp = {}
    try:
        for t in (data.get("header") or {}).get("competitions", [{}])[0].get("competitors", []):
            camp[str(t.get("id") or (t.get("team") or {}).get("id"))] = t.get("homeAway")
    except Exception:
        pass
    # statistiques d'équipe
    try:
        eqs = {t.get("homeAway"): {s.get("name"): s.get("displayValue") for s in t.get("statistics") or []}
               for t in (data.get("boxscore") or {}).get("teams", [])}
        for t in (data.get("boxscore") or {}).get("teams", []):
            camp.setdefault(str((t.get("team") or {}).get("id")), t.get("homeAway"))
        if "home" in eqs and "away" in eqs:
            for nom, lib, typ in STATS:
                d, e = _val(eqs["home"].get(nom)), _val(eqs["away"].get(nom))
                if d is None or e is None:
                    continue
                if typ == "ratio" and d <= 1 and e <= 1:
                    d, e = d * 100, e * 100
                f["stats"].append((lib, d, e, typ is not None))
    except Exception:
        pass
    # faits de match
    for k in data.get("keyEvents") or []:
        try:
            t = ((k.get("type") or {}).get("type") or (k.get("type") or {}).get("text") or "").lower()
            ico = next((v for c, v in TYPES_EVT.items() if c in t), None)
            if not ico:
                continue
            noms = [p.get("athlete", {}).get("displayName") for p in k.get("participants") or []]
            noms = [n for n in noms if n]
            if "substitution" in t and len(noms) >= 2:
                txt = f"{noms[0]} ↔ {noms[1]}"
            else:
                txt = noms[0] if noms else (k.get("shortText") or "")
                if "own" in t:
                    txt += " (c.s.c.)"
                elif "penalty" in t and "miss" not in t:
                    txt += " (pén.)"
            if "miss" in t or "saved" in t:
                continue
            f["evts"].append({"min": (k.get("clock") or {}).get("displayValue", ""), "ico": ico, "txt": txt,
                              "cote": "dom" if camp.get(str((k.get("team") or {}).get("id"))) == "home" else "ext"})
        except Exception:
            continue
    # compositions
    for r in data.get("rosters") or []:
        try:
            cote = "dom" if r.get("homeAway") == "home" else "ext"
            joueurs = r.get("roster") or []
            lig = lambda j: (j.get("jersey", ""), (j.get("athlete") or {}).get("displayName", ""),  # noqa: E731
                             (j.get("position") or {}).get("abbreviation", ""))
            f["compos"][cote] = {"formation": r.get("formation") or "",
                                 "titulaires": [lig(j) for j in joueurs if j.get("starter")],
                                 "remplacants": [lig(j) for j in joueurs if not j.get("starter")],
                                 "entres": {(j.get("athlete") or {}).get("displayName") for j in joueurs if j.get("subbedIn")}}
        except Exception:
            continue
    # forme : 5 derniers matchs
    for i, t in enumerate(data.get("lastFiveGames") or data.get("lastFiveGames".lower()) or []):
        try:
            tid = str((t.get("team") or {}).get("id"))
            cote = "dom" if camp.get(tid, "home" if i == 0 else "away") == "home" else "ext"
            f["forme"][cote] = [{"date": (e.get("gameDate") or "")[:10], "adv": e.get("opponent", {}).get("displayName", "")
                                 if isinstance(e.get("opponent"), dict) else str(e.get("opponent") or ""),
                                 "lieu": e.get("atVs", ""), "score": e.get("score", ""), "res": e.get("gameResult", ""),
                                 "comp": e.get("leagueAbbreviation") or e.get("competitionName") or ""}
                                for e in t.get("events") or []]
        except Exception:
            continue
    gi = data.get("gameInfo") or {}
    f["info"] = {"stade": (gi.get("venue") or {}).get("fullName", ""),
                 "ville": ((gi.get("venue") or {}).get("address") or {}).get("city", ""),
                 "spectateurs": gi.get("attendance"),
                 "arbitre": next((o.get("displayName") or o.get("fullName") for o in gi.get("officials") or []), "")}
    _FICHES[cle] = (time.time() + (30 if en_cours else 1800), f)
    if len(_FICHES) > 3000:
        for k in [k for k, v in _FICHES.items() if v[0] < time.time()]:
            del _FICHES[k]
    return f


# ----------------------------------------------------------------------------- équipes, classements, confrontations

_DIVERS = globals().get("_DIVERS") or {}


def _api_cache(chemin, duree, base=None):
    c = _DIVERS.get(chemin)
    if c and c[0] > time.time():
        return c[1]
    if base:
        data = None
        for b in (base, base.replace("site.api", "site.web.api")):
            try:
                data = _get(f"{b}/{chemin}")
                break
            except Exception:
                continue
    else:
        data, _ = _api(chemin)
    if data is None:
        return c[1] if c else None
    _DIVERS[chemin] = (time.time() + duree, data)
    if len(_DIVERS) > 3000:
        for k in [k for k, v in _DIVERS.items() if v[0] < time.time()]:
            del _DIVERS[k]
    return data


def _score(x):
    if isinstance(x, dict):
        x = x.get("displayValue", x.get("value"))
    return _num(x)


def _match_simple(ev, slug):
    """Un match d'un calendrier d'équipe (format un peu différent du tableau des scores)."""
    try:
        comp = ev["competitions"][0]
        eqs = {c["homeAway"]: c for c in comp["competitors"]}
        dom, ext = eqs["home"], eqs["away"]
        typ = (comp.get("status") or ev.get("status") or {}).get("type") or {}
        utc = datetime.strptime(ev["date"][:16], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
    except (KeyError, IndexError, ValueError, TypeError):
        return None
    fini = typ.get("state") == "post" or typ.get("completed")
    return {"id": str(ev.get("id")), "slug": ((ev.get("league") or {}).get("slug") or slug), "utc": utc,
            "etat": typ.get("state", "pre"), "fini": bool(fini),
            "dom": dom["team"].get("displayName", "?"), "ext": ext["team"].get("displayName", "?"),
            "id_dom": str(dom["team"].get("id") or dom.get("id")), "id_ext": str(ext["team"].get("id") or ext.get("id")),
            "logo_dom": (dom["team"].get("logos") or [{}])[0].get("href", "") or dom["team"].get("logo", ""),
            "logo_ext": (ext["team"].get("logos") or [{}])[0].get("href", "") or ext["team"].get("logo", ""),
            "bd": _score(dom.get("score")) if fini or typ.get("state") == "in" else None,
            "be": _score(ext.get("score")) if fini or typ.get("state") == "in" else None,
            "comp": (ev.get("league") or {}).get("abbreviation") or (ev.get("season") or {}).get("displayName", "")}


def saison_courante(d=None):
    d = d or date.today()
    return d.year if d.month >= 7 else d.year - 1


def calendrier_equipe(slug, tid, saison=None, a_venir=False):
    params = "&".join(([f"season={saison}"] if saison else []) + (["fixture=true"] if a_venir else []))
    chemin = f"{slug}/teams/{tid}/schedule" + (f"?{params}" if params else "")
    data = _api_cache(chemin, 600 if (a_venir or not saison) else 24 * 3600) or {}
    out = [m for m in (_match_simple(ev, slug) for ev in data.get("events") or []) if m]
    return out, data.get("team") or {}


def equipe(slug, tid):
    """Fiche d'une équipe : infos, championnat national, derniers résultats et prochains matchs
    (compétition du match + championnat national de l'équipe)."""
    info = (_api_cache(f"{slug}/teams/{tid}", 1800) or {}).get("team") or {}
    pays = str(info.get("slug") or "").split(".")[0]
    ligue = f"{pays}.1" if pays and f"{pays}.1" in COMPETITIONS else slug
    slugs = list(dict.fromkeys([ligue, slug]))
    taches = [(sl, v) for sl in slugs for v in (False, True)]
    with ThreadPoolExecutor(max_workers=4) as ex:
        lots = list(ex.map(lambda t: calendrier_equipe(t[0], tid, a_venir=t[1])[0], taches))
    vus, tous = set(), []
    for m in (x for lot in lots for x in lot):
        if m["id"] not in vus:
            vus.add(m["id"])
            tous.append(m)
    return {"nom": info.get("displayName", ""), "logo": (info.get("logos") or [{}])[0].get("href", ""),
            "resume": info.get("standingSummary", ""), "ligue": ligue,
            "bilan": (((info.get("record") or {}).get("items") or [{}])[0]).get("summary", ""),
            "resultats": sorted([m for m in tous if m["fini"]], key=lambda m: m["utc"], reverse=True),
            "programme": sorted([m for m in tous if not m["fini"]], key=lambda m: m["utc"])}


def classement(slug):
    """Classement(s) d'une compétition : liste de groupes (nom, lignes)."""
    data = _api_cache(f"{slug}/standings", 1800, base="https://site.api.espn.com/apis/v2/sports/soccer") or {}
    groupes = []
    for g in data.get("children") or ([data] if data.get("standings") else []):
        lignes = []
        for e in (g.get("standings") or {}).get("entries") or []:
            st_ = {x.get("name"): x.get("value") for x in e.get("stats") or []}
            t = e.get("team") or {}
            lignes.append({"rang": _num(st_.get("rank")), "id": str(t.get("id")), "nom": t.get("displayName", "?"),
                           "logo": (t.get("logos") or [{}])[0].get("href", ""),
                           "mj": _num(st_.get("gamesPlayed")), "v": _num(st_.get("wins")), "n": _num(st_.get("ties")),
                           "d": _num(st_.get("losses")), "bp": _num(st_.get("pointsFor")), "bc": _num(st_.get("pointsAgainst")),
                           "diff": _num(st_.get("pointDifferential")), "pts": _num(st_.get("points")),
                           "note": ((e.get("note") or {}).get("description") or ""),
                           "couleur": ((e.get("note") or {}).get("color") or "").replace("##", "#")})
        lignes.sort(key=lambda l: (l["rang"] or 99))
        if lignes:
            groupes.append((g.get("name") or "", lignes))
    return groupes


def confrontations(slug, a, b, n=5):
    """Derniers matchs entre les équipes a et b dans cette compétition (5 dernières saisons)."""
    s0 = saison_courante()
    with ThreadPoolExecutor(max_workers=5) as ex:
        lots = list(ex.map(lambda sz: calendrier_equipe(slug, a, sz)[0], range(s0, s0 - 5, -1)))
    vus, out = set(), []
    for m in (x for lot in lots for x in lot):
        if m["fini"] and {m["id_dom"], m["id_ext"]} == {str(a), str(b)} and m["id"] not in vus:
            vus.add(m["id"])
            out.append(m)
    return sorted(out, key=lambda m: m["utc"], reverse=True)[:n]


def effectif(slug, tid):
    data = _api_cache(f"{slug}/teams/{tid}/roster", 12 * 3600) or {}
    out = []
    for j in data.get("athletes") or []:
        try:
            out.append({"nom": j.get("displayName", ""), "num": j.get("jersey", ""),
                        "poste": (j.get("position") or {}).get("displayName") or (j.get("position") or {}).get("abbreviation", ""),
                        "age": j.get("age"), "pays": j.get("citizenship") or (j.get("flag") or {}).get("alt", "")})
        except AttributeError:
            continue
    return out
