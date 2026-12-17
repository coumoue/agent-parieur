"""Moteur multi-paris : probabilités, cotes, combinés et autocritique pour chaque type de pari.

Principe : pour chaque match on estime les buts attendus des deux équipes, on en déduit la
probabilité de chaque score (loi de Poisson), puis la probabilité de n'importe quel pari.
Quand la source donne des cotes (1X2, plus/moins de 2,5 buts), on les mélange au modèle.
L'autocritique rejoue la saison, vérifie chaque type de pari sur les vrais scores et corrige.
"""
import math
from collections import defaultdict
from datetime import date, timedelta

import agent_parieur as ap

MAXB = 9  # buts max par équipe dans la matrice des scores
MARGE_ESTIMEE = 0.07  # marge typique d'un bookmaker pour estimer une cote absente


# ----------------------------------------------------------------------------- catalogue des paris
# (code, libellé, famille, condition gagnante sur le score (i = domicile, j = extérieur))

def _marches():
    m = [
        ("1", "Victoire domicile", "Résultat (1X2)", lambda i, j: i > j),
        ("X", "Match nul", "Résultat (1X2)", lambda i, j: i == j),
        ("2", "Victoire extérieur", "Résultat (1X2)", lambda i, j: i < j),
        ("1X", "Domicile ou nul", "Double chance", lambda i, j: i >= j),
        ("X2", "Extérieur ou nul", "Double chance", lambda i, j: i <= j),
        ("12", "Domicile ou extérieur (pas de nul)", "Double chance", lambda i, j: i != j),
    ]
    for n in (0.5, 1.5, 2.5, 3.5, 4.5):
        k = int(n)
        s = f"{n}".replace(".", ",")
        m.append((f"O{k}5", f"Plus de {s} buts", "Nombre de buts", lambda i, j, k=k: i + j > k))
        if n > 0.5:
            m.append((f"U{k}5", f"Moins de {s} buts", "Nombre de buts", lambda i, j, k=k: i + j <= k))
    m += [
        ("BTTS", "Les deux équipes marquent", "Les deux marquent", lambda i, j: i > 0 and j > 0),
        ("NBTTS", "Les deux équipes ne marquent pas toutes les deux", "Les deux marquent",
         lambda i, j: i == 0 or j == 0),
        ("D05", "Domicile marque au moins 1 but", "Buts par équipe", lambda i, j: i >= 1),
        ("D15", "Domicile marque 2 buts ou plus", "Buts par équipe", lambda i, j: i >= 2),
        ("E05", "Extérieur marque au moins 1 but", "Buts par équipe", lambda i, j: j >= 1),
        ("E15", "Extérieur marque 2 buts ou plus", "Buts par équipe", lambda i, j: j >= 2),
        ("HD-15", "Handicap domicile -1,5 (gagne de 2 buts ou +)", "Handicap", lambda i, j: i - j >= 2),
        ("HE-15", "Handicap extérieur -1,5 (gagne de 2 buts ou +)", "Handicap", lambda i, j: j - i >= 2),
        ("HD+15", "Handicap domicile +1,5 (ne perd pas de 2 buts ou +)", "Handicap", lambda i, j: j - i <= 1),
        ("HE+15", "Handicap extérieur +1,5 (ne perd pas de 2 buts ou +)", "Handicap", lambda i, j: i - j <= 1),
        ("1&O15", "Domicile gagne et plus de 1,5 buts", "Paris combinés", lambda i, j: i > j and i + j >= 2),
        ("2&O15", "Extérieur gagne et plus de 1,5 buts", "Paris combinés", lambda i, j: j > i and i + j >= 2),
        ("1X&O15", "Domicile ou nul et plus de 1,5 buts", "Paris combinés", lambda i, j: i >= j and i + j >= 2),
        ("X2&O15", "Extérieur ou nul et plus de 1,5 buts", "Paris combinés", lambda i, j: j >= i and i + j >= 2),
        ("BTTS&O25", "Les deux marquent et plus de 2,5 buts", "Paris combinés",
         lambda i, j: i > 0 and j > 0 and i + j >= 3),
    ]
    return m


MARCHES = {c: {"code": c, "nom": n, "famille": f, "gagne": g} for c, n, f, g in _marches()}
# cases de la matrice des scores où chaque pari est gagnant (précalculé pour aller vite)
_CASES = {c: [(i, j) for i in range(MAXB + 1) for j in range(MAXB + 1) if m["gagne"](i, j)]
          for c, m in MARCHES.items()}
FAMILLES = list(dict.fromkeys(m["famille"] for m in MARCHES.values()))
MEILLEUR = "AUTO"  # « meilleur pari de chaque match »


def gagne(code, bd, be):
    return MARCHES[code]["gagne"](bd, be)


# ----------------------------------------------------------------------------- probabilités

def matrice(lam_d, lam_e):
    pd_ = [ap.poisson(i, lam_d) for i in range(MAXB + 1)]
    pe_ = [ap.poisson(j, lam_e) for j in range(MAXB + 1)]
    return [[a * b for b in pe_] for a in pd_]


def probas_modele(lam_d, lam_e):
    mat = matrice(lam_d, lam_e)
    return {c: sum(mat[i][j] for i, j in cases) for c, cases in _CASES.items()}


def probas_base(lam_d, lam_e):
    """Version rapide limitée au 1X2 et au plus/moins de 2,5 buts."""
    mat = matrice(lam_d, lam_e)
    return {c: sum(mat[i][j] for i, j in _CASES[c]) for c in ("1", "X", "2", "O25")}


def probas_marche(m):
    """Probabilités implicites des bookmakers (marge retirée) pour les paris qu'ils cotent."""
    out = {}
    h, d, a = m.get("cote_h"), m.get("cote_d"), m.get("cote_a")
    if h and d and a:
        ih, id_, ia = 1 / h, 1 / d, 1 / a
        t = ih + id_ + ia
        ph, pdr, pa = ih / t, id_ / t, ia / t
        out.update({"1": ph, "X": pdr, "2": pa, "1X": ph + pdr, "X2": pa + pdr, "12": ph + pa})
    po = ap.proba_marche(m.get("cote_over"), m.get("cote_under"))
    if po is not None:
        out.update({"O25": po, "U25": 1 - po})
    return out


def cotes_reelles(m):
    out = {}
    for code, k in (("1", "cote_h"), ("X", "cote_d"), ("2", "cote_a"), ("O25", "cote_over"), ("U25", "cote_under")):
        if m.get(k):
            out[code] = m[k]
    return out


def famille_marche(code):
    """Groupe de pondération modèle / bookmakers."""
    if code in ("1", "X", "2", "1X", "X2", "12"):
        return "1x2"
    if code in ("O25", "U25"):
        return "o25"
    return None


def _logit(p):
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def _sig(x):
    return 1 / (1 + math.exp(-x))


def calibrer(p, ab):
    if not ab:
        return p
    a, b = ab
    return _sig(a + b * _logit(p))


def probas_finales(pm, pmar, reglages):
    """Mélange modèle / bookmakers puis correction apprise pour chaque pari."""
    w = reglages.get("poids", {})
    cal = reglages.get("calibration", {})
    out = {}
    for c, p in pm.items():
        f = famille_marche(c)
        if f and c in pmar:
            p = (1 - w.get(f, 0.5)) * p + w.get(f, 0.5) * pmar[c]
        out[c] = min(max(calibrer(p, cal.get(c)), 0.01), 0.99)
    return out


def cote_estimee(p):
    return round(1 / (p * (1 + MARGE_ESTIMEE)), 2)


# ----------------------------------------------------------------------------- matchs à venir

REGLAGES_DEFAUT = {"prior": 4.0, "poids_prec": 0.35, "poids": {"1x2": 0.5, "o25": 0.5},
                   "facteurs": {}, "calibration": {}}


def analyser(top_n=10, jours=3, reglages=None):
    reg = {**REGLAGES_DEFAUT, **(reglages or {})}
    saison, saison_prec = ap.code_saison(), ap.code_saison(decalage=1)
    classement = ap.stats_championnats(saison)
    top = ap.divs_suivis(classement, top_n)
    debut = date.today()
    fin = debut + timedelta(days=jours)
    cal = [f for f in ap.charger_calendrier() if f["div"] in top and debut <= f["date"] <= fin
           and not ap.deja_commence(f)]
    modeles, matchs = {}, []
    for f in cal:
        if f["div"] not in modeles:
            modeles[f["div"]] = ap.ModeleLigue(ap.charger_resultats(f["div"], saison),
                                               ap.charger_resultats(f["div"], saison_prec),
                                               reg["poids_prec"], reg["prior"])
        mod = modeles[f["div"]]
        lam = mod.lambdas(f["dom"], f["ext"])
        if lam is None:
            continue
        fac = reg["facteurs"].get(f["div"], 1.0)
        ld, le = lam[0] * fac, lam[1] * fac
        pm = probas_modele(ld, le)
        pmar = probas_marche(f)
        p = probas_finales(pm, pmar, reg)
        reelles = cotes_reelles(f)
        cotes = {c: (reelles[c], True) if c in reelles else (cote_estimee(p[c]), False) for c in MARCHES}
        _, scores = ap.distribution_buts(ld, le)
        matchs.append({**f, "lam_dom": ld, "lam_ext": le, "buts_attendus": ld + le,
                       "p": p, "p_modele": pm, "p_marche": pmar, "cotes": cotes, "scores": scores,
                       "over_dom": mod.taux_over_equipe(f["dom"]), "over_ext": mod.taux_over_equipe(f["ext"])})
    matchs.sort(key=lambda m: (m["date"], m["heure"]))
    return {"top": top, "classement": classement, "debut": debut, "fin": fin,
            "nb_calendrier": len(cal), "matchs": matchs}


def options_match(m, marche, cote_min=1.15, reelles_seulement=False, fiabilite=None):
    """Les paris possibles d'un match pour le type choisi (ou tous pour « meilleur pari »)."""
    if isinstance(marche, (list, tuple, set)):
        codes = [c for c in marche if c in MARCHES]
    else:
        codes = list(MARCHES) if marche == MEILLEUR else [marche]
    out = []
    for c in codes:
        cote, reelle = m["cotes"][c]
        if cote < cote_min or (reelles_seulement and not reelle):
            continue
        if marche == MEILLEUR and fiabilite and fiabilite.get(c) is not None and fiabilite[c] < 0:
            continue  # l'autocritique a montré que ce pari est mal prédit : on l'évite en mode auto
        p = m["p"][c]
        out.append({"code": c, "p": p, "cote": cote, "reelle": reelle,
                    "valeur": p * cote - 1 if reelle else None})
    return out


def selectionner(matchs, marche="O25", taille=5, strategie="securite", p_min=0.6, cote_min=1.15,
                 exclure=(), max_par_ligue=2, fiabilite=None, repartir=True):
    """Construit un combiné. `marche` : un code, MEILLEUR, ou une liste de codes (plusieurs types de paris).
    Avec plusieurs types et `repartir`, chaque type choisi reçoit sa part des matchs (s'il a des candidats),
    puis les places restantes vont aux meilleurs paris, tous types choisis confondus."""
    exclure = set(exclure)
    plusieurs = isinstance(marche, (list, tuple, set)) and len(marche) > 1
    cle = {"securite": lambda o: o["p"],
           "equilibre": lambda o: o["p"] * min(o["cote"], 2.4),
           "valeur": lambda o: o["valeur"] if o["valeur"] is not None else -9}[strategie]
    cands = []  # (score, match, option) ; avec plusieurs types : la meilleure option de chaque type par match
    for m in matchs:
        if (m["dom"], m["ext"]) in exclure:
            continue
        opts = options_match(m, marche, cote_min if strategie != "equilibre" else max(cote_min, 1.40),
                             strategie == "valeur", fiabilite)
        opts = [o for o in opts if o["p"] >= (p_min if strategie == "securite" else p_min - 0.05)]
        if not opts:
            continue
        if plusieurs:
            for o in opts:
                cands.append((cle(o), m, o))
        else:
            best = max(opts, key=cle)
            cands.append((cle(best), m, best))
    cands.sort(key=lambda x: x[0], reverse=True)
    choix, equipes, par_ligue, par_type = [], set(), defaultdict(int), defaultdict(int)

    def passe(quota=None):
        for _, m, o in cands:
            if len(choix) == taille:
                return
            if m["dom"] in equipes or m["ext"] in equipes or par_ligue[m["div"]] >= max_par_ligue:
                continue
            if quota is not None and par_type[o["code"]] >= quota:
                continue
            choix.append({"match": m, **o})
            equipes.update((m["dom"], m["ext"])); par_ligue[m["div"]] += 1; par_type[o["code"]] += 1

    if plusieurs and repartir:
        types = [c for c in marche if c in MARCHES]
        for q in range(1, math.ceil(taille / max(1, len(types))) + 1):
            passe(q)  # tour par tour : 1 match par type, puis 2, ... pour un mélange équilibré
    passe()
    if plusieurs:  # remet les matchs dans l'ordre de qualité du pari
        choix.sort(key=cle, reverse=True)
    vus = {id(c["match"]) for c in choix}
    restants = []
    for _, m, o in cands:
        if id(m) not in vus:
            restants.append({"match": m, **o}); vus.add(id(m))
        if len(restants) == 6:
            break
    return {"choix": choix, "remplacants": restants, **totaux(choix)}


def totaux(choix):
    if not choix:
        return {"cote_totale": None, "proba_totale": None}
    return {"cote_totale": math.prod(c["cote"] for c in choix),
            "proba_totale": math.prod(c["p"] for c in choix)}


def meilleur_pari(m, cote_min=1.25, fiabilite=None):
    opts = options_match(m, MEILLEUR, cote_min, False, fiabilite)
    opts = [o for o in opts if o["p"] >= 0.55] or opts
    return max(opts, key=lambda o: o["p"] * min(o["cote"], 2.0)) if opts else None


# ----------------------------------------------------------------------------- autocritique

def _ll(p, y):
    p = min(max(p, 0.01), 0.99)
    return -math.log(p if y else 1 - p)


def _rejouer(div, saison, saison_prec, prior, pp, debut=20):
    matchs = ap.charger_resultats(div, saison)
    mod = ap.ModeleLigue((), ap.charger_resultats(div, saison_prec), pp, prior)
    out = []
    for i, m in enumerate(matchs):
        if i >= debut:
            lam = mod.lambdas(m["dom"], m["ext"])
            if lam is not None:
                out.append({"div": div, "date": m["date"], "dom": m["dom"], "ext": m["ext"],
                            "bd": m["bd"], "be": m["be"], "ld": lam[0], "le": lam[1],
                            "pmar": probas_marche(m), "reelles": cotes_reelles(m)})
        mod.ajouter(m, 1.0)
    return out


def autocritique(divs, min_matchs=300):
    """Rejoue la saison : chaque match est prédit avec seulement les matchs déjà joués, puis
    chaque type de pari est vérifié sur le vrai score. On garde les réglages qui se trompent
    le moins, on corrige les buts par championnat et on recalibre chaque pari."""
    grille = [(pr, pp) for pr in (2.0, 4.0, 8.0) for pp in (0.2, 0.35, 0.6)]
    base = {g: [] for g in grille}
    saisons = [(ap.code_saison(), ap.code_saison(decalage=1))]
    for g in grille:
        for d in divs:
            base[g] += _rejouer(d, *saisons[0], *g)
    if len(base[(4.0, 0.35)]) < min_matchs:
        saisons.append((ap.code_saison(decalage=1), ap.code_saison(decalage=2)))
        for g in grille:
            for d in divs:
                base[g] += _rejouer(d, *saisons[1], *g)
    for v in base.values():
        v.sort(key=lambda r: r["date"])
    n = len(base[(4.0, 0.35)])
    if n < 60:
        return {"n": n, "reglages": dict(REGLAGES_DEFAUT), "marches": [], "fiabilite": {},
                "lecons": ["Pas encore assez de matchs joués pour que je vérifie mes prédictions."]}
    coupe = int(n * 2 / 3)

    def apprendre(part):
        """Apprend tous les réglages sur une partie de l'historique (part = slice)."""
        # 1. forces des équipes : meilleure grille sur 1X2 + plus/moins 2,5 (modèle seul)
        best = None
        for g, recs in base.items():
            sc = 0.0
            for r in recs[part]:
                pm = probas_base(r["ld"], r["le"]) if "pm" not in r else r["pm"]
                r["pm"] = pm
                res = "1" if r["bd"] > r["be"] else ("X" if r["bd"] == r["be"] else "2")
                sc += -math.log(max(pm[res], 0.01)) + _ll(pm["O25"], r["bd"] + r["be"] >= 3)
            if best is None or sc < best[0]:
                best = (sc, g)
        g = best[1]
        recs = base[g][part]
        # 2. facteur de buts par championnat (rétréci)
        act, pred = defaultdict(float), defaultdict(float)
        for r in recs:
            act[r["div"]] += r["bd"] + r["be"]; pred[r["div"]] += r["ld"] + r["le"]
        moy = sum(pred.values()) / max(len(recs), 1)
        fac = {d: min(1.15, max(0.85, (act[d] + 60 * moy) / (pred[d] + 60 * moy))) for d in pred}
        pms = [probas_modele(r["ld"] * fac[r["div"]], r["le"] * fac[r["div"]]) for r in recs]
        # 3. poids des bookmakers par famille
        poids = {}
        for fam, codes in (("1x2", ("1", "X", "2")), ("o25", ("O25",))):
            meilleur = None
            for w in (0.0, 0.25, 0.5, 0.75, 0.9):
                sc = 0.0
                for r, pm in zip(recs, pms):
                    for c in codes:
                        p = pm[c] if c not in r["pmar"] else (1 - w) * pm[c] + w * r["pmar"][c]
                        sc += _ll(p, gagne(c, r["bd"], r["be"]))
                if meilleur is None or sc < meilleur[0]:
                    meilleur = (sc, w)
            poids[fam] = meilleur[1]
        reg = {"prior": g[0], "poids_prec": g[1], "poids": poids, "facteurs": fac, "calibration": {}}
        # 4. recalibrage de chaque pari (correction douce, gardée seulement si elle aide)
        brut = [probas_finales(pm, r["pmar"], reg) for r, pm in zip(recs, pms)]
        for c in MARCHES:
            ys = [gagne(c, r["bd"], r["be"]) for r in recs]
            ps = [b[c] for b in brut]
            ref = sum(_ll(p, y) for p, y in zip(ps, ys))
            meilleur = (ref, None)
            for a in (-0.3, -0.2, -0.1, 0.0, 0.1, 0.2, 0.3):
                for b in (0.8, 0.9, 1.0, 1.1):
                    if a == 0.0 and b == 1.0:
                        continue
                    sc = sum(_ll(calibrer(p, (a, b)), y) for p, y in zip(ps, ys))
                    if sc < meilleur[0] - 0.5:  # gain minimum pour éviter de corriger le bruit
                        meilleur = (sc, (a, b))
            if meilleur[1]:
                reg["calibration"][c] = meilleur[1]
        return g, reg

    def evaluer(g, reg, part):
        """Erreur moyenne et détails par pari sur une partie de l'historique."""
        det = {c: {"ll": 0.0, "n": 0, "p": 0.0, "y": 0, "choix": 0, "ok": 0} for c in MARCHES}
        for r in base[g][part]:
            f = reg["facteurs"].get(r["div"], 1.0)
            p = probas_finales(probas_modele(r["ld"] * f, r["le"] * f), r["pmar"], reg)
            for c in MARCHES:
                y = gagne(c, r["bd"], r["be"])
                d = det[c]; d["ll"] += _ll(p[c], y); d["n"] += 1; d["p"] += p[c]; d["y"] += y
                if p[c] >= 0.6:
                    d["choix"] += 1; d["ok"] += y
        return det

    # test honnête : on apprend sur les 2/3 anciens, on juge sur le tiers récent
    g_t, reg_t = apprendre(slice(0, coupe))
    test_apres = evaluer(g_t, reg_t, slice(coupe, None))
    test_avant = evaluer((4.0, 0.35), REGLAGES_DEFAUT, slice(coupe, None))
    # réglages finaux appris sur tout l'historique
    for v in base.values():
        for r in v:
            r.pop("pm", None)
    g, reg = apprendre(slice(None))
    complet = evaluer(g, reg, slice(None))

    fiab, lignes = {}, []
    for c, m in MARCHES.items():
        av, apr, tot = test_avant[c], test_apres[c], complet[c]
        gain = (av["ll"] - apr["ll"]) / av["ll"] if av["ll"] else 0.0
        reussite = tot["ok"] / tot["choix"] if tot["choix"] else None
        annonce = tot["p"] / tot["n"] if tot["n"] else None
        reel = tot["y"] / tot["n"] if tot["n"] else None
        # fiabilité : négative si les choix à 60 % et plus réussissent moins que prévu
        fiab[c] = None
        if tot["choix"] >= 15:
            fiab[c] = (reussite - 0.6) if reussite is not None else None
        lignes.append({"code": c, "nom": m["nom"], "famille": m["famille"], "n": tot["n"],
                       "annonce": annonce, "reel": reel, "choix": tot["choix"], "reussite": reussite,
                       "gain_test": gain, "corrige": c in reg["calibration"]})
    ll_av = sum(d["ll"] for d in test_avant.values())
    ll_ap = sum(d["ll"] for d in test_apres.values())
    gain_global = (ll_av - ll_ap) / ll_av if ll_av else 0.0

    recs = base[g]
    nom = lambda d: ap.CHAMPIONNATS[d].split(" - ")[1]
    lecons = [f"J'ai revérifié {n} matchs et {n * len(MARCHES)} pronostics ({len(MARCHES)} types de paris) "
              f"sur les vrais scores, du {recs[0]['date']:%d/%m/%Y} au {recs[-1]['date']:%d/%m/%Y}."]
    for fam, lib in (("1x2", "le résultat (1X2)"), ("o25", "le nombre de buts")):
        w = reg["poids"][fam]
        if w > 0.5:
            lecons.append(f"Pour {lib}, les cotes des bookmakers ont été plus fiables que mon modèle : "
                          f"je leur donne {w:.0%} du poids.")
        elif w < 0.5:
            lecons.append(f"Pour {lib}, mon modèle a fait mieux que les bookmakers : il pèse {1 - w:.0%}.")
    for d, f in sorted(reg["facteurs"].items(), key=lambda x: abs(x[1] - 1), reverse=True)[:3]:
        if abs(f - 1) >= 0.03:
            lecons.append(f"{nom(d)} : je " + ("sous-estimais" if f > 1 else "surestimais")
                          + f" le nombre de buts. J'ajuste de {100 * (f - 1):+.0f} %.")
    bons = sorted([l for l in lignes if l["choix"] >= 20 and l["reussite"] is not None],
                  key=lambda l: l["reussite"] - (l["annonce"] or 0), reverse=True)
    if bons:
        b = bons[0]
        lecons.append(f"Mon meilleur type de pari : « {b['nom']} », réussi {b['reussite']:.0%} du temps "
                      f"quand je l'annonçais à 60 % ou plus ({b['choix']} fois).")
    faibles = [l for l in lignes if fiab.get(l["code"]) is not None and fiab[l["code"]] < 0]
    for l in faibles[:3]:
        lecons.append(f"Point faible : « {l['nom']} » ne passe que {l['reussite']:.0%} du temps quand je le "
                      "donne à 60 % ou plus. Je l'ai recalibré et je l'écarte du mode « meilleur pari ».")
    nb_corr = len(reg["calibration"])
    if nb_corr:
        lecons.append(f"J'ai corrigé mes probabilités pour {nb_corr} types de paris où j'étais trop sûr ou trop prudent.")
    lecons.append(("Test sur les matchs les plus récents : mes réglages appris réduisent mon erreur de "
                   f"{gain_global:.1%}.") if gain_global > 0.002 else
                  "Test sur les matchs les plus récents : pas de gain net de mes nouveaux réglages, je reste prudent.")
    return {"n": n, "reglages": reg, "marches": lignes, "fiabilite": fiab, "gain_test": gain_global,
            "lecons": lecons, "debut": recs[0]["date"], "fin": recs[-1]["date"]}


def resultat(div, d, dom, ext):
    return ap.resultat_match(div, d, dom, ext)


def resultats_recents(divs, reglages, fiabilite=None, jours=7):
    """Ce que l'appli aurait conseillé sur les matchs déjà joués des derniers jours (prédits
    uniquement avec les matchs d'avant), puis vérifié sur le vrai score."""
    reg = {**REGLAGES_DEFAUT, **(reglages or {})}
    saison, saison_prec = ap.code_saison(), ap.code_saison(decalage=1)
    recs = []
    for d in divs:
        try:
            recs += _rejouer(d, saison, saison_prec, reg["prior"], reg["poids_prec"], debut=0)
        except Exception:
            continue
    if not recs:
        return []
    dernier = max(r["date"] for r in recs)
    limite = dernier - timedelta(days=jours - 1)
    out = []
    for r in recs:
        if r["date"] < limite:
            continue
        f = reg["facteurs"].get(r["div"], 1.0)
        p = probas_finales(probas_modele(r["ld"] * f, r["le"] * f), r["pmar"], reg)
        cotes = {c: (r["reelles"][c], True) if c in r["reelles"] else (cote_estimee(p[c]), False) for c in MARCHES}
        mp = meilleur_pari({"p": p, "cotes": cotes}, 1.25, fiabilite)
        if not mp:
            continue
        out.append({"div": r["div"], "date": r["date"], "dom": r["dom"], "ext": r["ext"],
                    "bd": r["bd"], "be": r["be"], "code": mp["code"], "p": mp["p"], "cote": mp["cote"],
                    "ok": gagne(mp["code"], r["bd"], r["be"]),
                    "probas": p, "cotes": cotes})  # pour recomposer les tickets et combinés de ce jour
    out.sort(key=lambda x: (x["date"], x["div"]), reverse=True)
    return out


# ----------------------------------------------------------------------------- tickets et combinés proposés
# Les mêmes fonctions servent à la page Tickets (matchs à venir) et à l'historique (matchs joués) :
# l'historique montre donc exactement les tickets que l'appli compose, vérifiés sur les vrais scores.

TICKETS = [  # (clé, titre, cote visée, cote min, cote max, proba min, matchs max)
    ("sur", "Ticket sûr", 2.0, 1.15, 1.60, 0.70, 4),
    ("moyen", "Cote moyenne", 5.0, 1.35, 2.20, 0.55, 5),
    ("gros", "Grosse cote", 20.0, 1.60, 3.50, 0.40, 7),
]


def options_ticket(m, cote_min, cote_max, mauvais=()):
    out = []
    for c in MARCHES:
        if c in mauvais:
            continue
        cote, reelle = m["cotes"][c]
        if cote_min <= cote <= cote_max:
            out.append({"code": c, "p": m["p"][c], "cote": cote, "reelle": reelle})
    return out


def ticket_cible(liste, cible, cote_min, cote_max, p_min, max_matchs, fiab=None, mauvais=(), exclus=()):
    """Compose un ticket : les paris les plus sûrs dans la fourchette de cotes, jusqu'à la cote visée."""
    fiab = fiab or {}
    cands = []
    for m in liste:
        if (m["dom"], m["ext"]) in exclus:
            continue
        ops = [o for o in options_ticket(m, cote_min, cote_max, mauvais) if o["p"] >= p_min]
        if ops:
            best = max(ops, key=lambda o: o["p"] * (1 + 0.15 * (fiab.get(o["code"]) or 0.6)))
            cands.append((m, best))
    cands.sort(key=lambda x: -x[1]["p"])
    choix, equipes = [], set()
    for m, o in cands:
        if m["dom"] in equipes or m["ext"] in equipes:
            continue
        choix.append((m, o)); equipes |= {m["dom"], m["ext"]}
        if math.prod(x[1]["cote"] for x in choix) >= cible or len(choix) >= max_matchs:
            break
    return choix


def paris_vedette(du_jour, mauvais=()):
    """(pronostic gratuit, pari du jour) d'une journée : chacun (match, pari) ou None."""
    tous = [(m, o) for m in du_jour for o in options_ticket(m, 1.5, 3.0, mauvais)]
    pari_jour = max(tous, key=lambda x: x[1]["p"]) if tous else None
    gratuits = [(m, o) for m in du_jour for o in options_ticket(m, 1.25, 2.0, mauvais)
                if not pari_jour or m is not pari_jour[0]]
    gratuit = max(gratuits, key=lambda x: x[1]["p"]) if gratuits else None
    return gratuit, pari_jour


def historique_tickets(recents, fiab=None, fiabilite=None):
    """Pour chaque jour joué : les tickets et combinés que l'appli proposait (calculés seulement avec
    les matchs d'avant, comme les pronostics de la page Résultats), puis vérifiés sur les vrais scores."""
    fiabilite = fiabilite or {}
    mauvais = {c for c, v in fiabilite.items() if v is not None and v < 0}
    out = []
    for d in sorted({r["date"] for r in recents}, reverse=True):
        ms = [{"div": r["div"], "date": r["date"], "heure": "", "dom": r["dom"], "ext": r["ext"],
               "bd": r["bd"], "be": r["be"], "p": r["probas"], "cotes": r["cotes"]}
              for r in recents if r["date"] == d and "probas" in r]
        if not ms:
            continue
        gratuit, pari_jour = paris_vedette(ms, mauvais)
        lots = [("gratuit", "Pronostic gratuit", [gratuit] if gratuit else []),
                ("jour", "Pari du jour", [pari_jour] if pari_jour else [])]
        for cle, titre, cible, cmin, cmax, pmin, nmax in TICKETS:
            lots.append((cle, titre, ticket_cible(ms, cible, cmin, cmax, pmin, nmax, fiab, mauvais)))
        S = selectionner(ms, "O25", 5, "securite", 0.6, 1.15, fiabilite=fiabilite)
        if len(S["choix"]) == 5:
            lots.append(("o25", "Combiné +2,5 buts (5 matchs)", [(c["match"], c) for c in S["choix"]]))
        for cle, titre, choix in lots:
            if not choix:
                continue
            jambes = [(m, {**o, "ok": gagne(o["code"], m["bd"], m["be"])}) for m, o in choix]
            out.append({"type": cle, "titre": titre, "date": d, "jambes": jambes,
                        "cote": math.prod(o["cote"] for _, o in choix),
                        "p": math.prod(o["p"] for _, o in choix),
                        "ok": all(o["ok"] for _, o in jambes)})
    return out
