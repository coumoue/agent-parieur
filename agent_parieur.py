#!/usr/bin/env python3
"""
Agent parieur : analyse des championnats et propositions de combinés "Plus de 2,5 buts".

Usage :
    python agent_parieur.py championnats          # classe les championnats par buts/match
    python agent_parieur.py combine               # propose un combiné de 5 matchs à venir
    python agent_parieur.py combine --jours 3 --taille 5 --top 10
    python agent_parieur.py backtest              # vérifie la fiabilité du modèle sur la saison passée

Données : football-data.co.uk (gratuit, résultats + cotes, mis à jour 2 fois par semaine).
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


# ----------------------------------------------------------------------------- données

def code_saison(d=None, decalage=0):
    """Saison 2026/27 -> '2627'. La saison bascule en juillet."""
    d = d or date.today()
    debut = d.year if d.month >= 7 else d.year - 1
    debut -= decalage
    return f"{debut % 100:02d}{(debut + 1) % 100:02d}"


def telecharger(url, nom_cache):
    os.makedirs(CACHE_DIR, exist_ok=True)
    chemin = os.path.join(CACHE_DIR, nom_cache)
    if os.path.exists(chemin) and time.time() - os.path.getmtime(chemin) < CACHE_HEURES * 3600:
        with open(chemin, "rb") as f:
            return f.read()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read()
        with open(chemin, "wb") as f:
            f.write(data)
        return data
    except Exception as e:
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


def charger_resultats(div, saison):
    rows = lire_csv(telecharger(f"{BASE}/mmz4281/{saison}/{div}.csv", f"{div}_{saison}.csv"))
    matchs = []
    for r in rows:
        hg, ag = flt(r.get("FTHG")), flt(r.get("FTAG"))
        d = parse_date(r.get("Date", ""))
        if hg is None or ag is None or d is None:
            continue
        matchs.append({"date": d, "dom": r["HomeTeam"], "ext": r["AwayTeam"],
                       "bd": int(hg), "be": int(ag),
                       "cote_over": flt(r.get("AvgC>2.5")) or flt(r.get("Avg>2.5")) or flt(r.get("B365>2.5")),
                       "cote_under": flt(r.get("AvgC<2.5")) or flt(r.get("Avg<2.5")) or flt(r.get("B365<2.5"))})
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
                    "cote_under": flt(r.get("Avg<2.5")) or flt(r.get("B365<2.5"))})
    return out


# ----------------------------------------------------------------------------- modèle

def proba_over25(lam_dom, lam_ext):
    """P(total buts >= 3) si les buts suivent deux lois de Poisson indépendantes."""
    lam = lam_dom + lam_ext
    p_0_1_2 = math.exp(-lam) * (1 + lam + lam * lam / 2)
    return 1 - p_0_1_2


class ModeleLigue:
    """Forces attaque/défense domicile et extérieur, avec rétrécissement vers la moyenne
    de la ligue (pour ne pas surréagir aux équipes avec peu de matchs) et un poids
    plus faible pour la saison précédente."""

    def __init__(self, matchs_actuels, matchs_precedents=(), poids_prec=0.35, prior=4.0):
        self.prior = prior
        s = defaultdict(lambda: [0.0] * 8)  # bm_dom, be_dom, n_dom, bm_ext, be_ext, n_ext, over, n
        tot_d = tot_e = n_tot = over_tot = 0.0
        for poids, matchs in ((poids_prec, matchs_precedents), (1.0, matchs_actuels)):
            for m in matchs:
                d, e = s[m["dom"]], s[m["ext"]]
                d[0] += poids * m["bd"]; d[1] += poids * m["be"]; d[2] += poids
                e[3] += poids * m["be"]; e[4] += poids * m["bd"]; e[5] += poids
                ov = 1.0 if m["bd"] + m["be"] >= 3 else 0.0
                for t in (d, e):
                    t[6] += poids * ov; t[7] += poids
                tot_d += poids * m["bd"]; tot_e += poids * m["be"]; n_tot += poids
                over_tot += poids * ov
        self.stats = s
        self.moy_dom = tot_d / n_tot if n_tot else 1.5
        self.moy_ext = tot_e / n_tot if n_tot else 1.2
        self.taux_over = over_tot / n_tot if n_tot else 0.5
        self.n = n_tot

    def _ratio(self, buts, n, moyenne):
        # moyenne bayésienne : (buts + prior*moyenne) / (n + prior) / moyenne
        return ((buts + self.prior * moyenne) / (n + self.prior)) / moyenne if moyenne else 1.0

    def lambdas(self, dom, ext):
        d, e = self.stats.get(dom), self.stats.get(ext)
        if d is None or e is None:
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


def proposer_combine(top_n=10, jours=3, taille=5, p_min=0.60, cote_min=1.30, exclure=()):
    """Renvoie un dict : ligues retenues, candidats, combiné choisi, remplaçants."""
    saison, saison_prec = code_saison(), code_saison(decalage=1)
    classement = stats_championnats(saison)
    top = [r["div"] for r in classement[:top_n]]
    aujourd_hui = date.today()
    fin = aujourd_hui + timedelta(days=jours)
    cal = [f for f in charger_calendrier() if f["div"] in top and aujourd_hui <= f["date"] <= fin
           and not deja_commence(f)]

    modeles, candidats = {}, []
    for f in cal:
        if f["div"] not in modeles:
            modeles[f["div"]] = ModeleLigue(charger_resultats(f["div"], saison),
                                            charger_resultats(f["div"], saison_prec))
        mod = modeles[f["div"]]
        p_mod = mod.proba(f["dom"], f["ext"])
        if p_mod is None:
            continue
        p_mar = proba_marche(f["cote_over"], f["cote_under"])
        p = proba_finale(p_mod, p_mar)
        candidats.append({**f, "p_modele": p_mod, "p_marche": p_mar, "p": p,
                          "buts_attendus": sum(mod.lambdas(f["dom"], f["ext"])),
                          "over_dom": mod.taux_over_equipe(f["dom"]),
                          "over_ext": mod.taux_over_equipe(f["ext"])})

    # cote disponible et pas trop basse, proba suffisante
    exclure = set(exclure)
    eligibles = [c for c in candidats if c["cote_over"] and c["cote_over"] >= cote_min
                 and c["p"] >= p_min and (c["dom"], c["ext"]) not in exclure]
    eligibles.sort(key=lambda c: c["p"], reverse=True)
    # une seule fois chaque équipe, au plus 2 matchs du même championnat
    choix, equipes, par_ligue = [], set(), defaultdict(int)
    for c in eligibles:
        if c["dom"] in equipes or c["ext"] in equipes or par_ligue[c["div"]] >= 2:
            continue
        choix.append(c); equipes |= {c["dom"], c["ext"]}; par_ligue[c["div"]] += 1
        if len(choix) == taille:
            break
    cote_tot = math.prod(c["cote_over"] for c in choix) if choix else None
    p_tot = math.prod(c["p"] for c in choix) if choix else None
    return {"top": top, "classement": classement, "debut": aujourd_hui, "fin": fin,
            "nb_calendrier": len(cal), "candidats": candidats, "choix": choix,
            "remplacants": [c for c in eligibles if c not in choix][:5],
            "cote_totale": cote_tot, "proba_totale": p_tot}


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
