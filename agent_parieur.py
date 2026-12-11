#!/usr/bin/env python3
"""
Agent parieur : analyse des championnats et propositions de combinés "Plus de 2,5 buts".

Usage :
    python agent_parieur.py championnats          # classe les championnats par buts/match
    python agent_parieur.py combine               # propose un combiné de 5 matchs à venir
    python agent_parieur.py combine --jours 3 --taille 5 --top 10
    python agent_parieur.py backtest              # vérifie la fiabilité du modèle sur la saison passée

Données : football-data.co.uk (gratuit, résultats + cotes, mis à jour 2 fois par semaine) pour les
championnats ; ESPN (gratuit, sans clé) pour la Ligue des champions, l'Europa League et la Conference League.
Aucune dépendance : Python 3.9+ standard suffit.

AVERTISSEMENT : outil d'analyse uniquement. Aucune garantie de gain.
Un combiné de 5 matchs perd la grande majorité du temps, même avec de bons pronostics.
"""
import argparse
import csv
import io
import math
import os
import sys
import time
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta

BASE = "https://www.football-data.co.uk"
CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "donnees")
CACHE_HEURES = 12

CHAMPIONNATS = {
    "E0": "Angleterre - Premier League", "E1": "Angleterre - Championship",
    "E2": "Angleterre - League One", "E3": "Angleterre - League Two",
    "EC": "Angleterre - National League",
    "SC0": "Écosse - Premiership", "SC1": "Écosse - Championship",
    "SC2": "Écosse - League One", "SC3": "Écosse - League Two",
    "D1": "Allemagne - Bundesliga", "D2": "Allemagne - 2. Bundesliga",
    "I1": "Italie - Serie A", "I2": "Italie - Serie B",
    "SP1": "Espagne - La Liga", "SP2": "Espagne - Segunda",
    "F1": "France - Ligue 1", "F2": "France - Ligue 2",
    "N1": "Pays-Bas - Eredivisie", "B1": "Belgique - Pro League",
    "P1": "Portugal - Liga", "T1": "Turquie - Süper Lig", "G1": "Grèce - Super League",
}

# Coupes d'Europe : absentes de football-data.co.uk, elles viennent de l'API publique d'ESPN.
# code -> (nom affiché, identifiant ESPN)
COUPES = {
    "CL": ("Europe - Ligue des champions", "uefa.champions"),
    "EL": ("Europe - Europa League", "uefa.europa"),
    "ECL": ("Europe - Conference League", "uefa.europa.conf"),
}
CHAMPIONNATS.update({code: nom for code, (nom, _) in COUPES.items()})

# Championnats « extra » de football-data.co.uk (un fichier par pays avec toutes les saisons) que l'API d'ESPN
# ne couvre pas. code -> (nom affiché, pays dans le fichier des matchs à venir)
FD_EXTRA = {
    "POL": ("Pologne - Ekstraklasa", "Poland"), "ROU": ("Roumanie - Liga 1", "Romania"),
    "SWZ": ("Suisse - Super League", "Switzerland"), "FIN": ("Finlande - Veikkausliiga", "Finland"),
    "IRL": ("Irlande - Premier Division", "Ireland"),
}
CHAMPIONNATS.update({code: nom for code, (nom, _) in FD_EXTRA.items()})

# Tous les autres championnats et coupes continentales de clubs publiés par l'API publique d'ESPN (liste
# complète de l'API, décembre 2026, sans ceux déjà couverts par football-data.co.uk). Le code est
# l'identifiant ESPN. Les résultats de la saison sont relus jour de match par jour de match (calendrier
# publié par ESPN) puis gardés sur disque sous forme compacte.
ESPN_LIGUES = {
    "aut.1": "Autriche - Bundesliga", "den.1": "Danemark - Superliga", "swe.1": "Suède - Allsvenskan",
    "nor.1": "Norvège - Eliteserien", "rus.1": "Russie - Premier League", "ned.2": "Pays-Bas - Eerste Divisie",
    "ksa.1": "Arabie saoudite - Saudi Pro League", "rsa.1": "Afrique du Sud - Premiership",
    "chn.1": "Chine - Super League", "jpn.1": "Japon - J1 League", "aus.1": "Australie - A-League",
    "ind.1": "Inde - Super League", "ind.2": "Inde - I-League",
    "usa.1": "États-Unis - MLS", "usa.usl.1": "États-Unis - USL Championship", "usa.usl.l1": "États-Unis - USL League One",
    "mex.1": "Mexique - Liga MX", "mex.2": "Mexique - Liga de Expansión",
    "bra.1": "Brésil - Série A", "bra.2": "Brésil - Série B",
    "arg.1": "Argentine - Liga Profesional", "arg.2": "Argentine - Primera Nacional", "arg.3": "Argentine - Primera B",
    "chi.1": "Chili - Primera División", "uru.1": "Uruguay - Primera División", "uru.2": "Uruguay - Segunda División",
    "col.1": "Colombie - Primera A", "per.1": "Pérou - Liga 1", "par.1": "Paraguay - Primera División",
    "ecu.1": "Équateur - Liga Pro", "ven.1": "Venezuela - Primera División", "bol.1": "Bolivie - División Profesional",
    "crc.1": "Costa Rica - Primera División", "hon.1": "Honduras - Liga Nacional", "gua.1": "Guatemala - Liga Nacional",
    "slv.1": "Salvador - Primera División",
    "eng.w.1": "Angleterre - Women's Super League (F)", "esp.w.1": "Espagne - Liga F (F)",
    "fra.w.1": "France - Première Ligue (F)", "ned.w.1": "Pays-Bas - Eredivisie (F)",
    "usa.nwsl": "États-Unis - NWSL (F)", "usa.w.usl.1": "États-Unis - USL Super League (F)",
    "mex.w.1": "Mexique - Liga MX Femenil (F)", "aus.w.1": "Australie - A-League (F)",
    "can.w.nsl": "Canada - Northern Super League (F)",
    "caf.champions": "Afrique - Ligue des champions CAF", "caf.confed": "Afrique - Coupe de la Confédération CAF",
    "conmebol.libertadores": "Amérique du Sud - Copa Libertadores",
    "conmebol.sudamericana": "Amérique du Sud - Copa Sudamericana",
    "afc.champions": "Asie - Ligue des champions AFC", "concacaf.champions": "Amérique du Nord - Coupe des champions CONCACAF",
}
CHAMPIONNATS.update(ESPN_LIGUES)
ESPN = "https://site.api.espn.com/apis/site/v2/sports/soccer"
ESPN_SECOURS = "https://site.web.api.espn.com/apis/site/v2/sports/soccer"  # même API, autre adresse
VERSION_DONNEES = "tous-championnats-1"  # à changer pour vider le cache de l'appli après une correction des données
ESPN_ETAT = {"panne_jusqua": 0.0, "erreur": None}  # si ESPN ne répond pas, on n'insiste pas 10 min


# ----------------------------------------------------------------------------- données

def code_saison(d=None, decalage=0):
    """Saison 2026/27 -> '2627'. La saison bascule en juillet."""
    d = d or date.today()
    debut = d.year if d.month >= 7 else d.year - 1
    debut -= decalage
    return f"{debut % 100:02d}{(debut + 1) % 100:02d}"


ERREURS = {}  # nom du fichier -> dernière erreur de téléchargement (pour le diagnostic)


def telecharger(url, nom_cache, heures=None, timeout=30, hors_ligne=False):
    os.makedirs(CACHE_DIR, exist_ok=True)
    chemin = os.path.join(CACHE_DIR, nom_cache)
    heures = CACHE_HEURES if heures is None else heures
    if os.path.exists(chemin) and time.time() - os.path.getmtime(chemin) < heures * 3600:
        with open(chemin, "rb") as f:
            return f.read()
    if hors_ligne:
        return open(chemin, "rb").read() if os.path.exists(chemin) else None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read()
        with open(chemin, "wb") as f:
            f.write(data)
        ERREURS.pop(nom_cache, None)
        return data
    except Exception as e:
        ERREURS[nom_cache] = f"{type(e).__name__}: {e}"
        if os.path.exists(chemin):  # on se rabat sur l'ancienne copie
            with open(chemin, "rb") as f:
                return f.read()
        print(f"  ! Impossible de télécharger {url} ({e})", file=sys.stderr)
        return None


def lire_csv(data):
    if not data:
        return []
    for enc in ("utf-8-sig", "latin-1"):
        try:
            texte = data.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    lignes = []
    for row in csv.DictReader(io.StringIO(texte)):
        row = {(k or "").strip(): (v or "").strip() for k, v in row.items()}
        if row.get("HomeTeam") and row.get("AwayTeam"):
            lignes.append(row)
    return lignes


def parse_date(s):
    for fmt in ("%d/%m/%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


JOURS = ["lun", "mar", "mer", "jeu", "ven", "sam", "dim"]


def jour(d):
    return f"{JOURS[d.weekday()]} {d:%d/%m}"


def flt(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def cotes_1x2(r):
    """Cotes moyennes du marché 1X2 (sinon Bet365)."""
    out = {}
    for k, cols in (("cote_h", ("AvgH", "B365H", "PSH", "AvgCH", "PSCH", "B365CH")),
                    ("cote_d", ("AvgD", "B365D", "PSD", "AvgCD", "PSCD", "B365CD")),
                    ("cote_a", ("AvgA", "B365A", "PSA", "AvgCA", "PSCA", "B365CA"))):
        out[k] = next((v for v in (flt(r.get(c)) for c in cols) if v), None)
    return out


def charger_resultats(div, saison):
    if div in COUPES:
        return charger_resultats_coupe(div, saison)
    if div in ESPN_LIGUES:
        return resultats_espn(div) if saison == code_saison() else []
    if div in FD_EXTRA:
        return resultats_fd_extra(div, saison)
    rows = lire_csv(telecharger(f"{BASE}/mmz4281/{saison}/{div}.csv", f"{div}_{saison}.csv"))
    matchs = []
    for r in rows:
        hg, ag = flt(r.get("FTHG")), flt(r.get("FTAG"))
        d = parse_date(r.get("Date", ""))
        if hg is None or ag is None or d is None:
            continue
        matchs.append({"date": d, "dom": r["HomeTeam"], "ext": r["AwayTeam"],
                       "bd": int(hg), "be": int(ag),
                       "cote_over": flt(r.get("Avg>2.5")) or flt(r.get("AvgC>2.5")) or flt(r.get("B365>2.5")),
                       "cote_under": flt(r.get("Avg<2.5")) or flt(r.get("AvgC<2.5")) or flt(r.get("B365<2.5")),
                       **cotes_1x2(r)})
    matchs.sort(key=lambda m: m["date"])
    return matchs


def maintenant_uk():
    """Les heures de football-data.co.uk sont à l'heure de Londres."""
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("Europe/London")).replace(tzinfo=None)
    except Exception:
        return datetime.utcnow()


def deja_commence(f):
    try:
        h, m = (int(x) for x in f["heure"].split(":")[:2])
    except (ValueError, AttributeError):
        return False
    return datetime(f["date"].year, f["date"].month, f["date"].day, h, m) <= maintenant_uk()


def charger_calendrier():
    rows = lire_csv(telecharger(f"{BASE}/fixtures.csv", "fixtures.csv"))
    out = []
    for r in rows:
        d = parse_date(r.get("Date", ""))
        if d is None or r.get("Div") not in CHAMPIONNATS:
            continue
        out.append({"div": r["Div"], "date": d, "heure": r.get("Time", ""),
                    "dom": r["HomeTeam"], "ext": r["AwayTeam"],
                    "cote_over": flt(r.get("Avg>2.5")) or flt(r.get("B365>2.5")),
                    "cote_under": flt(r.get("Avg<2.5")) or flt(r.get("B365<2.5")),
                    **cotes_1x2(r)})
    for div in COUPES:
        out += calendrier_coupe(div)
    out += calendrier_fd_extra()
    precharger_espn()
    for div in ESPN_LIGUES:
        out += a_venir_espn(div)
    return out


TOUS = 10_000  # « top » qui garde tous les championnats


def divs_suivis(classement, n=TOUS):
    """Les n championnats qui marquent le plus, plus les coupes d'Europe (toujours suivies)."""
    divs = [r["div"] for r in classement[:n]]
    return divs + [r["div"] for r in classement[n:] if r["div"] in COUPES]


# ----------------------------------------------------------------------------- coupes d'Europe (ESPN)

def _cote_decimale(x):
    """Cote américaine (+150, -120) -> cote décimale (2.50, 1.83). Une cote déjà décimale est gardée."""
    t = str(x).strip() if x is not None else ""
    v = flt(t.replace("+", ""))
    if v is None:
        return None
    if t.startswith(("+", "-")) or abs(v) >= 100:
        if abs(v) < 100:
            return None
        return round(1 + v / 100, 3) if v > 0 else round(1 + 100 / -v, 3)
    return v if 1.01 <= v < 100 else None


def _cotes_espn(comp):
    """Cotes 1X2 et +/- 2,5 buts quand ESPN les publie (formats ancien et nouveau)."""
    out = {"cote_h": None, "cote_d": None, "cote_a": None, "cote_over": None, "cote_under": None}
    for o in comp.get("odds") or []:
        try:
            ml = o.get("moneyline") or {}
            for k, cote in (("cote_h", (ml.get("home") or {}) or o.get("homeTeamOdds") or {}),
                            ("cote_d", (ml.get("draw") or {}) or o.get("drawOdds") or {}),
                            ("cote_a", (ml.get("away") or {}) or o.get("awayTeamOdds") or {})):
                val = ((cote.get("close") or {}).get("odds") or (cote.get("open") or {}).get("odds")
                       or cote.get("moneyLine"))
                out[k] = out[k] or _cote_decimale(val)
            tot = o.get("total") or {}
            ov, un = tot.get("over") or {}, tot.get("under") or {}
            ligne = str((ov.get("close") or {}).get("line") or "").lstrip("ou") or o.get("overUnder")
            if flt(ligne) == 2.5:
                out["cote_over"] = out["cote_over"] or _cote_decimale(
                    (ov.get("close") or {}).get("odds") or o.get("overOdds"))
                out["cote_under"] = out["cote_under"] or _cote_decimale(
                    (un.get("close") or {}).get("odds") or o.get("underOdds"))
        except AttributeError:
            continue
    if not (out["cote_h"] and out["cote_d"] and out["cote_a"]):
        out.update(cote_h=None, cote_d=None, cote_a=None)
    if not (out["cote_over"] and out["cote_under"]):
        out.update(cote_over=None, cote_under=None)
    return out


def _matchs_espn(div, jour, heures=None):
    """Matchs d'une coupe un jour donné, tels que publiés par ESPN (l'API refuse les plages de dates)."""
    import json
    url = f"{ESPN}/{COUPES[div][1]}/scoreboard?dates={jour:%Y%m%d}"
    nom = f"{div}_{jour:%Y%m%d}.json"
    hors_ligne = time.time() < ESPN_ETAT["panne_jusqua"]
    data = telecharger(url, nom, heures, timeout=12, hors_ligne=hors_ligne)
    if nom in ERREURS and not hors_ligne:
        data = telecharger(url.replace(ESPN, ESPN_SECOURS), nom, heures, timeout=12)
    if nom in ERREURS and not hors_ligne:
        ESPN_ETAT.update(panne_jusqua=time.time() + 600, erreur=ERREURS[nom])
    elif data and not hors_ligne:
        ESPN_ETAT.update(panne_jusqua=0.0, erreur=None)
    try:
        events = json.loads(data.decode("utf-8")).get("events", []) if data else []
    except (ValueError, UnicodeDecodeError):
        return []
    return _lire_events(div, events)


def _lire_events(div, events):
    """Événements ESPN -> matchs (heures de Londres, comme football-data.co.uk)."""
    out = []
    for ev in events:
        try:
            comp = ev["competitions"][0]
            equipes = {c["homeAway"]: c for c in comp["competitors"]}
            dom, ext = equipes["home"], equipes["away"]
            utc = datetime.strptime(ev["date"][:16], "%Y-%m-%dT%H:%M")
        except (KeyError, IndexError, ValueError, TypeError):
            continue
        try:
            from zoneinfo import ZoneInfo
            lond = utc.replace(tzinfo=ZoneInfo("UTC")).astimezone(ZoneInfo("Europe/London")).replace(tzinfo=None)
        except Exception:
            lond = utc
        statut = (comp.get("status") or ev.get("status") or {}).get("type") or {}
        out.append({"div": div, "date": lond.date(), "heure": f"{lond:%H:%M}",
                    "dom": dom["team"].get("displayName") or dom["team"].get("name"),
                    "ext": ext["team"].get("displayName") or ext["team"].get("name"),
                    "etat": statut.get("state"), "fini": bool(statut.get("completed")),
                    "bd": flt(dom.get("score")), "be": flt(ext.get("score")),
                    **_cotes_espn(comp)})
    return out


def _jours_de_match(saison):
    """Jours où une coupe d'Europe peut jouer : mardi, mercredi, jeudi d'août à juin,
    plus les week-ends de fin mai et juin (finales)."""
    an = 2000 + int(saison[:2])
    d, fin = date(an, 8, 1), min(date(an + 1, 6, 15), date.today())
    out = []
    while d <= fin:
        if d.weekday() in (1, 2, 3) or (d >= date(an + 1, 5, 15) and d.weekday() in (5, 6)):
            out.append(d)
        d += timedelta(days=1)
    return out


def _matchs_espn_jours(div, jours):
    """Télécharge plusieurs jours en parallèle. Les jours passés ne changent plus : cache 30 jours."""
    from concurrent.futures import ThreadPoolExecutor
    limite = date.today() - timedelta(days=3)
    with ThreadPoolExecutor(max_workers=8) as ex:
        listes = ex.map(lambda j: _matchs_espn(div, j, 30 * 24 if j < limite else None), jours)
    vus, out = set(), []
    for liste in listes:
        for m in liste:
            cle = (m["date"], m["dom"], m["ext"])
            if cle not in vus:
                vus.add(cle); out.append(m)
    return out


def charger_resultats_coupe(div, saison):
    """Résultats d'une saison de coupe (août à juin)."""
    matchs = []
    for m in _matchs_espn_jours(div, _jours_de_match(saison)):
        if m["fini"] and m["etat"] == "post" and m["bd"] is not None and m["be"] is not None:
            matchs.append({"date": m["date"], "dom": m["dom"], "ext": m["ext"],
                           "bd": int(m["bd"]), "be": int(m["be"]),
                           **{k: m[k] for k in ("cote_over", "cote_under", "cote_h", "cote_d", "cote_a")}})
    matchs.sort(key=lambda m: m["date"])
    return matchs


def calendrier_coupe(div, jours=14):
    """Matchs de coupe à venir sur les prochains jours."""
    auj = date.today()
    out = []
    for m in _matchs_espn_jours(div, [auj + timedelta(days=k) for k in range(jours + 1)]):
        if m["etat"] == "pre":
            out.append({k: m[k] for k in ("div", "date", "heure", "dom", "ext", "cote_over", "cote_under",
                                          "cote_h", "cote_d", "cote_a")})
    return out


# ----------------------------------------------------------------------------- championnats « extra » (football-data)

def _lire_csv_brut(data):
    if not data:
        return []
    for enc in ("utf-8-sig", "latin-1"):
        try:
            texte = data.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    return [{(k or "").strip(): (v or "").strip() for k, v in r.items()} for r in csv.DictReader(io.StringIO(texte))]


def _ligne_extra(r):
    dom = r.get("Home") or r.get("HomeTeam")
    ext = r.get("Away") or r.get("AwayTeam")
    d = parse_date(r.get("Date", ""))
    if not dom or not ext or d is None:
        return None
    return {"date": d, "heure": r.get("Time", ""), "dom": dom, "ext": ext,
            "bd": flt(r.get("HG") or r.get("FTHG")), "be": flt(r.get("AG") or r.get("FTAG")),
            "cote_over": flt(r.get("Avg>2.5")) or flt(r.get("AvgC>2.5")) or flt(r.get("B365>2.5")),
            "cote_under": flt(r.get("Avg<2.5")) or flt(r.get("AvgC<2.5")) or flt(r.get("B365<2.5")),
            **cotes_1x2(r)}


def resultats_fd_extra(div, saison):
    """Un fichier par pays avec toutes les saisons : la saison voulue = la n-ième plus récente du fichier."""
    rows = _lire_csv_brut(telecharger(f"{BASE}/new/{div}.csv", f"{div}_new.csv"))
    saisons = []
    for r in rows:
        if r.get("Season") and r["Season"] not in saisons:
            saisons.append(r["Season"])
    try:
        decalage = int(code_saison()[:2]) - int(saison[:2])
        voulue = saisons[-1 - decalage]
    except (IndexError, ValueError):
        return []
    matchs = []
    for r in rows:
        if r.get("Season") != voulue:
            continue
        m = _ligne_extra(r)
        if m and m["bd"] is not None and m["be"] is not None:
            m["bd"], m["be"] = int(m["bd"]), int(m["be"])
            m.pop("heure")
            matchs.append(m)
    matchs.sort(key=lambda m: m["date"])
    return matchs


def calendrier_fd_extra():
    pays = {p: code for code, (_, p) in FD_EXTRA.items()}
    out = []
    for r in _lire_csv_brut(telecharger(f"{BASE}/new_league_fixtures.csv", "new_league_fixtures.csv")):
        div = pays.get(r.get("Country", ""))
        m = _ligne_extra(r) if div else None
        if m:
            m.pop("bd"); m.pop("be")
            out.append({"div": div, **m})
    return out


# ----------------------------------------------------------------------------- championnats ESPN (tous les autres)

import json as _json
import threading as _threading

_ESPN_MEM = globals().get("_ESPN_MEM") or {}            # slug -> données compactes (gardées au rechargement)
_ESPN_VERROUS = globals().get("_ESPN_VERROUS") or defaultdict(_threading.Lock)
ESPN_LIGUES_ETAT = globals().get("ESPN_LIGUES_ETAT") or {"erreurs": {}, "precharge": 0.0}


def _espn_scoreboard(slug, jour):
    """Une page ESPN (une compétition, un jour). None si ESPN ne répond pas."""
    url = f"{ESPN}/{slug}/scoreboard?dates={jour:%Y%m%d}"
    for u in (url, url.replace(ESPN, ESPN_SECOURS)):
        for essai in range(2):
            try:
                req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
                with urllib.request.urlopen(req, timeout=12) as r:
                    return _json.loads(r.read().decode("utf-8"))
            except Exception as e:  # noqa: BLE001
                ESPN_LIGUES_ETAT["erreurs"][slug] = f"{type(e).__name__}: {e}"
                time.sleep(0.5 * (essai + 1))
    return None


def _vers_json(m):
    return {**m, "date": m["date"].isoformat()}


def _depuis_json(m):
    return {**m, "date": date.fromisoformat(m["date"])}


def _calendrier_espn(data):
    """Jours de match de la saison publiés par ESPN (jour ESPN = heure de New York)."""
    try:
        lg = (data.get("leagues") or [{}])[0]
        if lg.get("calendarType") not in (None, "day"):
            return []
        jours = set()
        for x in lg.get("calendar") or []:
            if isinstance(x, str) and len(x) >= 10:
                jours.add(x[:10].replace("-", ""))
        return sorted(jours)
    except (AttributeError, IndexError, TypeError):
        return []


def charger_espn(slug, jours_futurs=14):
    """Met à jour le cache compact d'une compétition ESPN : jours de match passés (une seule fois quand
    ils sont terminés) et à venir (toutes les CACHE_HEURES). Renvoie {jour: [matchs]}."""
    from concurrent.futures import ThreadPoolExecutor
    with _ESPN_VERROUS[slug]:
        chemin = os.path.join(CACHE_DIR, f"espn_{slug}.json")
        d = _ESPN_MEM.get(slug)
        if d is None:
            try:
                with open(chemin, encoding="utf-8") as f:
                    d = _json.load(f)
            except (OSError, ValueError):
                d = {}
            d.setdefault("jours", {})
        maintenant = time.time()
        ttl = CACHE_HEURES * 3600
        auj = date.today()
        # calendrier de la saison (et matchs du jour) : relu toutes les CACHE_HEURES
        if maintenant - d.get("cal_t", 0) > ttl or "cal" not in d:
            data = _espn_scoreboard(slug, auj)
            if data is not None:
                cal = _calendrier_espn(data)
                if not cal:  # pas de calendrier publié : on regarde les 21 derniers jours
                    cal = [f"{auj - timedelta(days=k):%Y%m%d}" for k in range(21, -1, -1)]
                d["cal"], d["cal_t"] = cal, maintenant
                d["jours"][f"{auj:%Y%m%d}"] = {"t": maintenant,
                                               "m": [_vers_json(m) for m in _lire_events(slug, data.get("events") or [])]}
        limite = f"{auj + timedelta(days=jours_futurs):%Y%m%d}"
        recent = f"{auj - timedelta(days=2):%Y%m%d}"
        a_lire = []
        for j in d.get("cal", []):
            if j > limite:
                continue
            info = d["jours"].get(j)
            if info is None:
                a_lire.append(j)
            elif j >= recent or info.get("t", 0) < datetime.strptime(j, "%Y%m%d").timestamp() + 2 * 86400:
                if maintenant - info.get("t", 0) > ttl:  # jour récent ou à venir : peut encore changer
                    a_lire.append(j)
        if a_lire:
            with ThreadPoolExecutor(max_workers=5) as ex:
                pages = list(ex.map(lambda j: (j, _espn_scoreboard(slug, datetime.strptime(j, "%Y%m%d").date())),
                                    a_lire))
            for j, data in pages:
                if data is not None:
                    d["jours"][j] = {"t": maintenant,
                                     "m": [_vers_json(m) for m in _lire_events(slug, data.get("events") or [])]}
            try:
                os.makedirs(CACHE_DIR, exist_ok=True)
                with open(chemin + ".tmp", "w", encoding="utf-8") as f:
                    _json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
                os.replace(chemin + ".tmp", chemin)
            except OSError:
                pass
        _ESPN_MEM[slug] = d
        return d["jours"]


def _matchs_espn_ligue(slug):
    vus, out = set(), []
    jours = charger_espn(slug)
    for j in sorted(jours):
        for m in jours[j]["m"]:
            cle = (m["date"], m["dom"], m["ext"])
            if cle not in vus:
                vus.add(cle); out.append(_depuis_json(m))
    return out


def resultats_espn(slug):
    """Matchs terminés de la saison en cours."""
    out = []
    for m in _matchs_espn_ligue(slug):
        if m["fini"] and m["etat"] == "post" and m["bd"] is not None and m["be"] is not None:
            out.append({"date": m["date"], "dom": m["dom"], "ext": m["ext"], "bd": int(m["bd"]), "be": int(m["be"]),
                        **{k: m[k] for k in ("cote_over", "cote_under", "cote_h", "cote_d", "cote_a")}})
    out.sort(key=lambda m: m["date"])
    return out


def a_venir_espn(slug, jours=14):
    auj = date.today()
    return [{k: m[k] for k in ("div", "date", "heure", "dom", "ext", "cote_over", "cote_under",
                               "cote_h", "cote_d", "cote_a")}
            for m in _matchs_espn_ligue(slug)
            if m["etat"] == "pre" and auj <= m["date"] <= auj + timedelta(days=jours)]


def precharger_espn(force=False):
    """Charge toutes les compétitions ESPN en parallèle (au plus une fois toutes les 10 minutes)."""
    from concurrent.futures import ThreadPoolExecutor
    if not force and time.time() - ESPN_LIGUES_ETAT["precharge"] < 600:
        return
    ESPN_LIGUES_ETAT["precharge"] = time.time()
    with ThreadPoolExecutor(max_workers=4) as ex:
        list(ex.map(lambda s: _essayer(charger_espn, s), ESPN_LIGUES))


def _essayer(f, *a):
    try:
        return f(*a)
    except Exception as e:  # noqa: BLE001
        print(f"  ! {f.__name__}{a} : {e}", file=sys.stderr)
        return None


# ----------------------------------------------------------------------------- modèle

def proba_over25(lam_dom, lam_ext):
    """P(total buts >= 3) si les buts suivent deux lois de Poisson indépendantes."""
    lam = lam_dom + lam_ext
    p_0_1_2 = math.exp(-lam) * (1 + lam + lam * lam / 2)
    return 1 - p_0_1_2


class ModeleLigue:
    """Forces attaque/défense domicile et extérieur, avec rétrécissement vers la moyenne
    de la ligue (pour ne pas surréagir aux équipes avec peu de matchs) et un poids
    plus faible pour la saison précédente. Le modèle peut être nourri match après match."""

    def __init__(self, matchs_actuels=(), matchs_precedents=(), poids_prec=0.35, prior=4.0):
        self.prior = prior
        self.stats = defaultdict(lambda: [0.0] * 8)  # bm_dom, be_dom, n_dom, bm_ext, be_ext, n_ext, over, n
        self.tot_d = self.tot_e = self.n = self.over_tot = 0.0
        for m in matchs_precedents:
            self.ajouter(m, poids_prec)
        for m in matchs_actuels:
            self.ajouter(m, 1.0)

    def ajouter(self, m, poids=1.0):
        d, e = self.stats[m["dom"]], self.stats[m["ext"]]
        d[0] += poids * m["bd"]; d[1] += poids * m["be"]; d[2] += poids
        e[3] += poids * m["be"]; e[4] += poids * m["bd"]; e[5] += poids
        ov = 1.0 if m["bd"] + m["be"] >= 3 else 0.0
        for t in (d, e):
            t[6] += poids * ov; t[7] += poids
        self.tot_d += poids * m["bd"]; self.tot_e += poids * m["be"]; self.n += poids
        self.over_tot += poids * ov

    @property
    def moy_dom(self):
        return self.tot_d / self.n if self.n else 1.5

    @property
    def moy_ext(self):
        return self.tot_e / self.n if self.n else 1.2

    @property
    def taux_over(self):
        return self.over_tot / self.n if self.n else 0.5

    def _ratio(self, buts, n, moyenne):
        # moyenne bayésienne : (buts + prior*moyenne) / (n + prior) / moyenne
        return ((buts + self.prior * moyenne) / (n + self.prior)) / moyenne if moyenne else 1.0

    def lambdas(self, dom, ext):
        d, e = self.stats.get(dom), self.stats.get(ext)
        if d is None or e is None or not self.n:
            return None
        att_d = self._ratio(d[0], d[2], self.moy_dom)
        def_e = self._ratio(e[4], e[5], self.moy_dom)
        att_e = self._ratio(e[3], e[5], self.moy_ext)
        def_d = self._ratio(d[1], d[2], self.moy_ext)
        return self.moy_dom * att_d * def_e, self.moy_ext * att_e * def_d

    def taux_over_equipe(self, equipe):
        t = self.stats.get(equipe)
        if not t or not t[7]:
            return None
        return t[6] / t[7]

    def proba(self, dom, ext):
        l = self.lambdas(dom, ext)
        if l is None:
            return None
        return proba_over25(*l)


def proba_marche(cote_over, cote_under):
    """Probabilité implicite des bookmakers, marge retirée."""
    if not cote_over or not cote_under:
        return None
    a, b = 1 / cote_over, 1 / cote_under
    return a / (a + b)


def proba_finale(p_modele, p_marche, poids_marche=0.5):
    """Le marché est une source d'information très forte : on mélange les deux."""
    if p_marche is None:
        return p_modele
    return (1 - poids_marche) * p_modele + poids_marche * p_marche


# ----------------------------------------------------------------------------- commandes

def stats_championnats(saison):
    if saison == code_saison():
        precharger_espn()
    res = []
    for div, nom in CHAMPIONNATS.items():
        matchs = charger_resultats(div, saison)
        if len(matchs) < 10:
            continue
        n = len(matchs)
        buts = sum(m["bd"] + m["be"] for m in matchs)
        over = sum(1 for m in matchs if m["bd"] + m["be"] >= 3)
        btts = sum(1 for m in matchs if m["bd"] > 0 and m["be"] > 0)
        res.append({"div": div, "nom": nom, "n": n, "buts_match": buts / n,
                    "over25": over / n, "btts": btts / n})
    res.sort(key=lambda r: r["buts_match"], reverse=True)
    return res


def cmd_championnats(args):
    saison = code_saison()
    print(f"\nChampionnats classés par buts par match (saison {saison[:2]}/{saison[2:]}, en cours)\n")
    actu = stats_championnats(saison)
    prec = {r["div"]: r for r in stats_championnats(code_saison(decalage=1))}
    print(f"{'#':>2}  {'Championnat':<32} {'Matchs':>6} {'Buts/m':>7} {'+2,5':>6} {'LDBM':>6} {'Saison préc.':>13}")
    print("-" * 80)
    for i, r in enumerate(actu, 1):
        p = prec.get(r["div"])
        ps = f"{p['buts_match']:.2f} / {p['over25']:.0%}" if p else "-"
        print(f"{i:>2}  {r['nom']:<32} {r['n']:>6} {r['buts_match']:>7.2f} {r['over25']:>6.0%} {r['btts']:>6.0%} {ps:>13}")
    print("\n+2,5 = % de matchs avec 3 buts ou plus. LDBM = les deux équipes marquent.")
    return actu


STRATEGIES = {
    "securite": "Sécurité : les matchs les plus probables",
    "equilibre": "Équilibré : bonne proba avec de meilleures cotes",
    "valeur": "Valeur : là où notre proba dépasse le plus celle des bookmakers",
}


def analyser_matchs(top_n=10, jours=3, params=None, corrections=None):
    """Analyse tous les matchs à venir des championnats les plus prolifiques.
    params / corrections viennent de l'autocritique (sinon réglages par défaut)."""
    params = {**PARAMS_DEFAUT, **(params or {})}
    corrections = corrections or {}
    saison, saison_prec = code_saison(), code_saison(decalage=1)
    classement = stats_championnats(saison)
    top = divs_suivis(classement, top_n)
    aujourd_hui = date.today()
    fin = aujourd_hui + timedelta(days=jours)
    cal = [f for f in charger_calendrier() if f["div"] in top and aujourd_hui <= f["date"] <= fin
           and not deja_commence(f)]
    modeles, candidats = {}, []
    for f in cal:
        if f["div"] not in modeles:
            modeles[f["div"]] = ModeleLigue(charger_resultats(f["div"], saison),
                                            charger_resultats(f["div"], saison_prec),
                                            params["poids_prec"], params["prior"])
        mod = modeles[f["div"]]
        lam = mod.lambdas(f["dom"], f["ext"])
        if lam is None:
            continue
        p_mod = proba_over25(*lam)
        p_mar = proba_marche(f["cote_over"], f["cote_under"])
        p = min(max(proba_finale(p_mod, p_mar, params["poids_marche"])
                    + corrections.get(f["div"], 0.0), 0.03), 0.97)
        candidats.append({**f, "p_modele": p_mod, "p_marche": p_mar, "p": p,
                          "lam_dom": lam[0], "lam_ext": lam[1], "buts_attendus": sum(lam),
                          "valeur": p * f["cote_over"] - 1 if f["cote_over"] else None,
                          "over_dom": mod.taux_over_equipe(f["dom"]),
                          "over_ext": mod.taux_over_equipe(f["ext"])})
    candidats.sort(key=lambda c: (c["date"], c["heure"]))
    return {"top": top, "classement": classement, "debut": aujourd_hui, "fin": fin,
            "nb_calendrier": len(cal), "candidats": candidats}


def selectionner(candidats, taille=5, strategie="securite", p_min=0.60, cote_min=1.30,
                 exclure=(), max_par_ligue=2):
    exclure = set(exclure)
    if strategie == "equilibre":
        cote_min = max(cote_min, 1.45)
        p_min = max(p_min - 0.03, 0.5)
    elif strategie == "valeur":
        p_min = max(p_min - 0.05, 0.5)
    eligibles = [c for c in candidats if c["cote_over"] and c["cote_over"] >= cote_min
                 and c["p"] >= p_min and (c["dom"], c["ext"]) not in exclure]
    cle = {"securite": lambda c: c["p"],
           "equilibre": lambda c: c["p"] * min(c["cote_over"], 2.2),
           "valeur": lambda c: c["valeur"]}[strategie]
    eligibles.sort(key=cle, reverse=True)
    choix, equipes, par_ligue = [], set(), defaultdict(int)
    for c in eligibles:
        if c["dom"] in equipes or c["ext"] in equipes or par_ligue[c["div"]] >= max_par_ligue:
            continue
        choix.append(c); equipes |= {c["dom"], c["ext"]}; par_ligue[c["div"]] += 1
        if len(choix) == taille:
            break
    return {"choix": choix, "remplacants": [c for c in eligibles if c not in choix][:5],
            **totaux(choix)}


def totaux(choix):
    if not choix:
        return {"cote_totale": None, "proba_totale": None}
    return {"cote_totale": math.prod(c["cote_over"] for c in choix),
            "proba_totale": math.prod(c["p"] for c in choix)}


def proposer_combine(top_n=10, jours=3, taille=5, p_min=0.60, cote_min=1.30, exclure=(),
                     strategie="securite"):
    r = analyser_matchs(top_n, jours)
    r.update(selectionner(r["candidats"], taille, strategie, p_min, cote_min, exclure))
    return r


# ----------------------------------------------------------------------------- autocritique

PARAMS_DEFAUT = {"prior": 4.0, "poids_prec": 0.35, "poids_marche": 0.5}
GRILLE_PRIOR = (2.0, 4.0, 8.0)
GRILLE_PREC = (0.2, 0.35, 0.6)
GRILLE_MARCHE = (0.0, 0.25, 0.5, 0.75, 0.9)


def _logloss(p, y):
    p = min(max(p, 0.02), 0.98)
    return -math.log(p if y else 1 - p)


def _p_avec(r, pm, corr=0.0):
    p = proba_finale(r["pm"], r["pmar"], pm) + corr
    return min(max(p, 0.03), 0.97)


def _rejouer(div, saison, saison_prec, prior, pp, debut=20):
    """Rejoue une saison : chaque match est prédit avec uniquement les matchs déjà joués."""
    matchs = charger_resultats(div, saison)
    mod = ModeleLigue((), charger_resultats(div, saison_prec), pp, prior)
    out = []
    for i, m in enumerate(matchs):
        if i >= debut:
            lam = mod.lambdas(m["dom"], m["ext"])
            if lam is not None:
                out.append({"div": div, "date": m["date"], "dom": m["dom"], "ext": m["ext"],
                            "score": f"{m['bd']}-{m['be']}", "y": m["bd"] + m["be"] >= 3,
                            "pm": proba_over25(*lam), "pmar": proba_marche(m["cote_over"], m["cote_under"]),
                            "cote": m["cote_over"]})
        mod.ajouter(m, 1.0)
    return out


def autocritique(divs, min_matchs=300):
    """Vérifie les prédictions passées sur les vrais résultats, mesure les erreurs et
    choisit les réglages (et une correction par championnat) qui se trompent le moins.
    Tout est recalculé depuis les données : rien à stocker."""
    saisons = [(code_saison(), code_saison(decalage=1))]
    base = {}
    for prior in GRILLE_PRIOR:
        for pp in GRILLE_PREC:
            recs = []
            for div in divs:
                recs += _rejouer(div, *saisons[0], prior, pp)
            base[(prior, pp)] = recs
    n = len(base[(4.0, 0.35)])
    if n < min_matchs:  # début de saison : on ajoute la saison passée
        saisons.append((code_saison(decalage=1), code_saison(decalage=2)))
        for (prior, pp), recs in base.items():
            for div in divs:
                recs += _rejouer(div, *saisons[1], prior, pp)
    for recs in base.values():
        recs.sort(key=lambda r: r["date"])
    n = len(base[(4.0, 0.35)])
    if n < 50:
        return {"n": n, "params": dict(PARAMS_DEFAUT), "corrections": {}, "lecons": [
            "Pas encore assez de matchs joués pour que je vérifie mes prédictions."]}

    def score(recs, pm, corr=None, part=slice(None)):
        sel = recs[part]
        return sum(_logloss(_p_avec(r, pm, (corr or {}).get(r["div"], 0.0)), r["y"]) for r in sel) / max(len(sel), 1)

    def meilleurs(part):
        best = None
        for (prior, pp), recs in base.items():
            for pm in GRILLE_MARCHE:
                sc = score(recs, pm, part=part)
                if best is None or sc < best[0]:
                    best = (sc, prior, pp, pm)
        return best

    def corrections(recs, pm, part=slice(None)):
        biais = defaultdict(lambda: [0.0, 0])
        for r in recs[part]:
            b = biais[r["div"]]; b[0] += r["y"] - _p_avec(r, pm); b[1] += 1
        # correction rétrécie : on ne corrige fortement qu'avec beaucoup de matchs
        return {d: max(-0.08, min(0.08, s / (k + 60))) for d, (s, k) in biais.items()}

    # 1) test honnête : on apprend sur les 2/3 les plus anciens, on juge sur le dernier tiers
    coupe = int(n * 2 / 3)
    _, pr, pp, pm = meilleurs(slice(0, coupe))
    corr_test = corrections(base[(pr, pp)], pm, slice(0, coupe))
    avant = score(base[(4.0, 0.35)], 0.5, part=slice(coupe, None))
    apres = score(base[(pr, pp)], pm, corr_test, slice(coupe, None))
    gain_test = (avant - apres) / avant if avant else 0.0

    # 2) réglages finaux appris sur tout l'historique
    sc_final, pr, pp, pm = meilleurs(slice(None))
    recs = base[(pr, pp)]
    corr = corrections(recs, pm)
    params = {"prior": pr, "poids_prec": pp, "poids_marche": pm}

    # calibration avant / après
    def calib(fn, liste):
        t = defaultdict(lambda: [0, 0])
        for r in liste:
            p = fn(r); k = min(int(p * 10), 9); t[k][0] += 1; t[k][1] += r["y"]
        return [(k * 10, a, b / a) for k, (a, b) in sorted(t.items()) if a >= 5]
    cal_avant = calib(lambda r: _p_avec(r, 0.5), base[(4.0, 0.35)])
    cal_apres = calib(lambda r: _p_avec(r, pm, corr.get(r["div"], 0.0)), recs)

    # vérification des choix « Sécurité » jour par jour (5 meilleurs matchs >= 60 %, cote >= 1,30)
    par_jour = defaultdict(list)
    for r in recs:
        par_jour[r["date"]].append(r)
    choix, combis = [], []
    for d in sorted(par_jour):
        cands = [r for r in par_jour[d] if r["cote"] and r["cote"] >= 1.3]
        cands.sort(key=lambda r: _p_avec(r, pm, corr.get(r["div"], 0.0)), reverse=True)
        top = [r for r in cands if _p_avec(r, pm, corr.get(r["div"], 0.0)) >= 0.6][:5]
        for r in top:
            choix.append({**r, "p": _p_avec(r, pm, corr.get(r["div"], 0.0))})
        if len(top) == 5:
            combis.append((d, all(r["y"] for r in top), math.prod(r["cote"] for r in top)))
    reussite = sum(c["y"] for c in choix) / len(choix) if choix else None
    rendement = (sum((c["cote"] - 1) if c["y"] else -1 for c in choix) / len(choix)) if choix else None

    # par championnat
    ligues = []
    for d in divs:
        rd = [r for r in recs if r["div"] == d]
        if not rd:
            continue
        p_moy = sum(_p_avec(r, pm) for r in rd) / len(rd)
        y_moy = sum(r["y"] for r in rd) / len(rd)
        ch = [c for c in choix if c["div"] == d]
        ligues.append({"div": d, "n": len(rd), "annonce": p_moy, "reel": y_moy, "correction": corr.get(d, 0.0),
                       "choix": len(ch), "reussite_choix": (sum(c["y"] for c in ch) / len(ch)) if ch else None})

    # leçons en clair
    nom = lambda d: CHAMPIONNATS[d].split(" - ")[1]
    lecons = [f"J'ai revérifié {n} de mes prédictions sur les vrais résultats "
              f"(du {recs[0]['date']:%d/%m/%Y} au {recs[-1]['date']:%d/%m/%Y})."]
    if pm > 0.5:
        lecons.append(f"Les cotes des bookmakers se sont montrées plus fiables que mon modèle seul : "
                      f"je leur donne maintenant {pm:.0%} du poids (au lieu de 50 %).")
    elif pm < 0.5:
        lecons.append(f"Mon modèle a mieux prédit que les cotes des bookmakers : il pèse maintenant "
                      f"{1 - pm:.0%} dans la décision (au lieu de 50 %).")
    if pp != 0.35:
        lecons.append("La saison passée " + ("compte davantage" if pp > 0.35 else "compte moins")
                      + " dans mes calculs, car c'est ce qui a réduit mes erreurs.")
    if pr != 4.0:
        lecons.append("Je réagis " + ("plus vite" if pr < 4.0 else "moins vite")
                      + " aux résultats récents des équipes.")
    for l in sorted(ligues, key=lambda l: abs(l["correction"]), reverse=True)[:3]:
        if abs(l["correction"]) >= 0.015:
            sens = "sous-estimé" if l["correction"] > 0 else "surestimé"
            lecons.append(f"{nom(l['div'])} : j'avais {sens} les +2,5 buts (annoncé {l['annonce']:.0%}, réel "
                          f"{l['reel']:.0%} sur {l['n']} matchs). Je corrige de {l['correction']*100:+.0f} points.")
    mauvais = [l for l in ligues if l["choix"] >= 8 and l["reussite_choix"] is not None and l["reussite_choix"] < 0.55]
    for l in mauvais[:2]:
        lecons.append(f"Attention : en {nom(l['div'])}, mes choix ne passent que {l['reussite_choix']:.0%} du temps. "
                      "Je le prends en compte, mais méfie-toi de ce championnat.")
    if reussite is not None:
        lecons.append(f"Mes choix « Sécurité » auraient réussi {reussite:.0%} du temps sur {len(choix)} matchs.")
    if combis:
        g = sum(1 for _, ok, _ in combis if ok)
        lecons.append(f"Combinés de 5 que j'aurais proposés : {g} gagnés sur {len(combis)}.")
    if gain_test > 0.002:
        lecons.append(f"Test sur les matchs les plus récents : ces réglages réduisent mon erreur de {gain_test:.1%}.")
    else:
        lecons.append("Test sur les matchs les plus récents : mes nouveaux réglages n'apportent pas de gain net, "
                      "je reste prudent.")
    return {"n": n, "params": params, "corrections": corr, "gain_test": gain_test,
            "erreur": sc_final, "calibration_avant": cal_avant, "calibration_apres": cal_apres,
            "ligues": ligues, "reussite": reussite, "rendement": rendement,
            "combis": combis, "choix_recents": choix[-25:][::-1], "lecons": lecons}


# ----------------------------------------------------------------------------- fiches de match

def poisson(k, lam):
    return math.exp(-lam) * lam ** k / math.factorial(k)


def distribution_buts(lam_dom, lam_ext, kmax=7):
    """Probabilité de chaque total de buts (le dernier = kmax ou plus) et scores les plus probables."""
    tot = [poisson(k, lam_dom + lam_ext) for k in range(kmax)]
    tot.append(max(0.0, 1 - sum(tot)))
    scores = sorted(((poisson(i, lam_dom) * poisson(j, lam_ext), f"{i}-{j}")
                     for i in range(7) for j in range(7)), reverse=True)[:5]
    return tot, scores


def matchs_ligue(div):
    """Matchs joués sur 3 saisons (pour la forme et les confrontations)."""
    out = []
    for d in (2, 1, 0):
        out += charger_resultats(div, code_saison(decalage=d))
    return out


def forme(matchs, equipe, n=6):
    joues = [m for m in matchs if equipe in (m["dom"], m["ext"])][-n:]
    res = []
    for m in reversed(joues):
        dom = m["dom"] == equipe
        pour, contre = (m["bd"], m["be"]) if dom else (m["be"], m["bd"])
        res.append({"date": m["date"], "lieu": "Dom." if dom else "Ext.",
                    "adversaire": m["ext"] if dom else m["dom"], "score": f"{pour}-{contre}",
                    "total": m["bd"] + m["be"],
                    "resultat": "V" if pour > contre else ("N" if pour == contre else "D")})
    return res


def confrontations(matchs, a, b, n=6):
    h = [m for m in matchs if {m["dom"], m["ext"]} == {a, b}][-n:]
    return [{"date": m["date"], "match": f"{m['dom']} {m['bd']}-{m['be']} {m['ext']}",
             "total": m["bd"] + m["be"]} for m in reversed(h)]


def stats_equipes(div):
    """Tableau par équipe pour la saison en cours."""
    matchs = charger_resultats(div, code_saison())
    s = defaultdict(lambda: {"mj": 0, "bp": 0, "bc": 0, "over": 0, "over_dom": [0, 0], "over_ext": [0, 0]})
    for m in matchs:
        ov = m["bd"] + m["be"] >= 3
        for eq, dom, bp, bc in ((m["dom"], True, m["bd"], m["be"]), (m["ext"], False, m["be"], m["bd"])):
            t = s[eq]
            t["mj"] += 1; t["bp"] += bp; t["bc"] += bc; t["over"] += ov
            k = "over_dom" if dom else "over_ext"
            t[k][0] += ov; t[k][1] += 1
    lignes = []
    for eq, t in s.items():
        lignes.append({"Équipe": eq, "MJ": t["mj"], "Buts pour": t["bp"], "Buts contre": t["bc"],
                       "Buts/match": round((t["bp"] + t["bc"]) / t["mj"], 2),
                       "% +2,5": round(100 * t["over"] / t["mj"]),
                       "% +2,5 dom.": round(100 * t["over_dom"][0] / t["over_dom"][1]) if t["over_dom"][1] else None,
                       "% +2,5 ext.": round(100 * t["over_ext"][0] / t["over_ext"][1]) if t["over_ext"][1] else None})
    lignes.sort(key=lambda l: l["% +2,5"], reverse=True)
    return lignes


def resultat_match(div, d, dom, ext):
    """Score final si le match est joué et publié, sinon None."""
    for m in charger_resultats(div, code_saison(d)):
        if m["dom"] == dom and m["ext"] == ext and abs((m["date"] - d).days) <= 1:
            return m["bd"], m["be"]
    return None


def coup_envoi_local(d, heure, fuseau="Africa/Abidjan"):
    """Date et heure du coup d'envoi en heure locale (Abidjan = GMT), sans fuseau attaché."""
    try:
        h, m = (int(x) for x in heure.split(":")[:2])
    except (ValueError, AttributeError):
        h, m = 12, 0
    try:
        from zoneinfo import ZoneInfo
        dt = datetime(d.year, d.month, d.day, h, m, tzinfo=ZoneInfo("Europe/London"))
        return dt.astimezone(ZoneInfo(fuseau)).replace(tzinfo=None)
    except Exception:
        return datetime(d.year, d.month, d.day, h, m)


def heure_locale(d, heure, fuseau="Africa/Abidjan"):
    """Convertit l'heure de Londres en heure locale (Abidjan = GMT)."""
    try:
        from zoneinfo import ZoneInfo
        h, m = (int(x) for x in heure.split(":")[:2])
        dt = datetime(d.year, d.month, d.day, h, m, tzinfo=ZoneInfo("Europe/London"))
        return dt.astimezone(ZoneInfo(fuseau)).strftime("%H:%M")
    except Exception:
        return heure


def cmd_combine(args):
    r = proposer_combine(args.top, args.jours, args.taille, args.p_min, args.cote_min)
    print(f"\nChampionnats retenus (top {args.top} en buts/match) : "
          + ", ".join(CHAMPIONNATS[d].split(' - ')[1] for d in r["top"]))
    if not r["nb_calendrier"]:
        print(f"\nAucun match à venir trouvé dans ces championnats d'ici {args.jours} jours.")
        print("Le calendrier de football-data.co.uk est mis à jour le mardi et le vendredi.")
        return []
    choix = r["choix"]
    print(f"\n{len(r['candidats'])} matchs analysés entre le {r['debut']:%d/%m} et le {r['fin']:%d/%m}.\n")
    if len(choix) < args.taille:
        print(f"Seulement {len(choix)} match(s) passent les filtres (proba >= {args.p_min:.0%}, "
              f"cote >= {args.cote_min}). Essaie --jours plus grand ou --p-min plus bas.\n")
    if not choix:
        return []
    print(f"COMBINÉ PROPOSÉ : Plus de 2,5 buts sur {len(choix)} matchs\n")
    for i, c in enumerate(choix, 1):
        pm = f"{c['p_marche']:.0%}" if c["p_marche"] is not None else "-"
        print(f" {i}. {jour(c['date'])} {c['heure']:>5}  {c['dom']} - {c['ext']}  "
              f"({CHAMPIONNATS[c['div']].split(' - ')[1]})")
        print(f"    cote {c['cote_over']:.2f} | proba estimée {c['p']:.0%} "
              f"(modèle {c['p_modele']:.0%}, bookmakers {pm}) | buts attendus {c['buts_attendus']:.1f}")
        print(f"    % +2,5 cette saison : {c['dom']} {c['over_dom']:.0%}, {c['ext']} {c['over_ext']:.0%}")
    cote_tot, p_tot = r["cote_totale"], r["proba_totale"]
    print(f"\nCote totale : {cote_tot:.2f}   Probabilité estimée que TOUT passe : {p_tot:.1%}")
    print(f"Espérance selon le modèle pour 1 000 F misés : {1000 * (p_tot * cote_tot - 1):+.0f} F")
    print("\nRappel : même à 70 % par match, un combiné de 5 ne passe qu'environ 1 fois sur 6.")
    print("Mise uniquement ce que tu peux te permettre de perdre.")
    if r["remplacants"]:
        print("\nRemplaçants possibles :")
        for c in r["remplacants"]:
            print(f"  - {c['dom']} - {c['ext']} ({c['div']}, {c['date']:%d/%m}) cote {c['cote_over']:.2f}, proba {c['p']:.0%}")
    return choix


def backtest(top_n=10, p_min=0.60, cote_min=1.30):
    """Rejoue la saison précédente : avant chaque match, le modèle ne connaît que les
    matchs déjà joués. Mesure si les probabilités annoncées sont réalistes."""
    saison, saison_prec = code_saison(decalage=1), code_saison(decalage=2)
    top = [r["div"] for r in stats_championnats(saison)[:top_n]]
    tranches = defaultdict(lambda: [0, 0])
    paris = []
    for div in top:
        matchs = charger_resultats(div, saison)
        prec = charger_resultats(div, saison_prec)
        for i, m in enumerate(matchs):
            if i < 40:
                continue
            mod = ModeleLigue(matchs[:i], prec)
            p_mod = mod.proba(m["dom"], m["ext"])
            if p_mod is None:
                continue
            p = proba_finale(p_mod, proba_marche(m["cote_over"], m["cote_under"]))
            reel = m["bd"] + m["be"] >= 3
            t = min(int(p * 10), 9)
            tranches[t][0] += 1; tranches[t][1] += reel
            if m["cote_over"] and p >= p_min and m["cote_over"] >= cote_min:
                paris.append((m["date"], p, m["cote_over"], reel))
    paris.sort(key=lambda x: x[0])
    res = {"saison": saison, "top": top,
           "calibration": [(t * 10, n, o / n) for t, (n, o) in sorted(tranches.items())],
           "nb_paris": len(paris)}
    if paris:
        res["reussite"] = sum(r for *_, r in paris) / len(paris)
        res["rendement_simple"] = sum((c - 1) if r else -1 for _, _, c, r in paris) / len(paris)
        nb_c = len(paris) // 5
        gagnes, profit = 0, 0.0
        for k in range(nb_c):
            bloc = paris[5 * k:5 * k + 5]
            if all(r for *_, r in bloc):
                gagnes += 1; profit += math.prod(c for _, _, c, _ in bloc) - 1
            else:
                profit -= 1
        res.update(nb_combines=nb_c, combines_gagnes=gagnes,
                   rendement_combine=profit / nb_c if nb_c else None)
    return res


def cmd_backtest(args):
    r = backtest(args.top, args.p_min, args.cote_min)
    s = r["saison"]
    print(f"\nBacktest saison {s[:2]}/{s[2:]} sur : {', '.join(r['top'])}\n")
    print("Calibration (la colonne 'réel' doit être proche de 'annoncé') :")
    print(f"{'annoncé':>10} {'matchs':>8} {'réel':>8}")
    for t, n, taux in r["calibration"]:
        print(f"{t:>4}-{t+10:<3}% {n:>8} {taux:>8.0%}")
    if r["nb_paris"]:
        print(f"\nParis simples sélectionnés (proba >= {args.p_min:.0%}, cote >= {args.cote_min}) : {r['nb_paris']}")
        print(f"Réussite : {r['reussite']:.0%}   Rendement à mise fixe : {r['rendement_simple']:+.1%}")
        if r["nb_combines"]:
            print(f"Combinés de 5 simulés : {r['nb_combines']}, gagnés : {r['combines_gagnes']} "
                  f"({r['combines_gagnes']/r['nb_combines']:.0%}), rendement : {r['rendement_combine']:+.1%}")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Agent parieur : combinés Plus de 2,5 buts")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("championnats", help="classer les championnats par buts/match")
    for nom in ("combine", "backtest"):
        p = sub.add_parser(nom)
        p.add_argument("--top", type=int, default=10, help="nb de championnats les plus prolifiques retenus")
        p.add_argument("--p-min", type=float, default=0.60, help="proba minimale par match")
        p.add_argument("--cote-min", type=float, default=1.30, help="cote minimale par match")
        if nom == "combine":
            p.add_argument("--jours", type=int, default=3, help="horizon en jours")
            p.add_argument("--taille", type=int, default=5, help="nombre de matchs dans le combiné")
    args = ap.parse_args()
    {"championnats": cmd_championnats, "combine": cmd_combine, "backtest": cmd_backtest}[args.cmd](args)


def _dans_streamlit():
    try:
        from streamlit import runtime
        return runtime.exists()
    except Exception:
        return False


if __name__ == "__main__":
    if _dans_streamlit():
        # Si Streamlit Cloud lance ce fichier au lieu de app.py, on affiche quand même l'appli.
        import runpy
        runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.py"), run_name="__main__")
    else:
        main()
