"""Assistant de l'application : discute avec l'utilisateur et propose des paris à partir des
pronostics du moment.

Deux modes :
- « IA » : un modèle Claude (API Anthropic) qui utilise les outils ci-dessous pour lire les
  pronostics, construire des combinés et consulter l'autocritique. Activé quand une clé
  ANTHROPIC_API_KEY est présente dans les secrets Streamlit.
- « intégré » : sans clé, un assistant plus simple qui comprend les demandes courantes
  (type de pari, nombre de matchs, jour, heure, stratégie) et répond avec le même moteur.

Dans les deux cas, l'assistant s'appuie sur l'autocritique, recalculée en continu à partir des
vrais résultats : ses propositions s'affinent sans qu'on touche au code.
"""
import json
import re
import unicodedata
from datetime import date, datetime, time, timedelta

import agent_parieur as ap
import marches as M

MODELE_IA = "claude-opus-5-5"

# ----------------------------------------------------------------------------- outils communs

def _filtrer(matchs, debut=None, fin=None, ligues=None):
    out = []
    for m in matchs:
        ko = ap.coup_envoi_local(m["date"], m["heure"])
        if debut and ko < debut:
            continue
        if fin and ko > fin:
            continue
        if ligues and m["div"] not in ligues:
            continue
        out.append(m)
    return out


def _dt(s, defaut=None):
    if not s:
        return defaut
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            pass
    return defaut


def _ligues_depuis_noms(noms):
    if not noms:
        return None
    out = set()
    for n in noms:
        n2 = _norm(n)
        for code, nom in ap.CHAMPIONNATS.items():
            if n2 in _norm(nom) or n2 == code.lower():
                out.add(code)
    return out or None


def _resume_match(m, codes=("1", "X", "2", "O25", "BTTS", "1X", "X2")):
    return {"match": f"{m['dom']} - {m['ext']}", "championnat": ap.CHAMPIONNATS[m["div"]],
            "coup_envoi_gmt": ap.coup_envoi_local(m["date"], m["heure"]).strftime("%Y-%m-%d %H:%M"),
            "buts_attendus": round(m["buts_attendus"], 2), "score_probable": m["scores"][0][1],
            "probas": {M.MARCHES[c]["nom"]: round(m["p"][c], 3) for c in codes},
            "cotes": {M.MARCHES[c]["nom"]: {"cote": m["cotes"][c][0], "source": "bookmakers" if m["cotes"][c][1] else "estimée"}
                      for c in codes}}


def outil_lister_matchs(ctx, debut=None, fin=None, championnats=None, limite=30):
    ms = _filtrer(ctx["matchs"], _dt(debut), _dt(fin), _ligues_depuis_noms(championnats))
    return {"nombre": len(ms), "matchs": [_resume_match(m) for m in ms[:limite]]}


def outil_fiche_match(ctx, equipe):
    e = _norm(equipe)
    for m in ctx["matchs"]:
        if e in _norm(m["dom"]) or e in _norm(m["ext"]):
            return _resume_match(m, tuple(M.MARCHES))
    return {"erreur": f"Aucun match à venir trouvé pour « {equipe} »."}


def outil_proposer_combine(ctx, type_pari="O25", nb_matchs=5, strategie="securite", proba_min=0.6,
                           cote_min=1.2, debut=None, fin=None, championnats=None, exclure_equipes=None):
    if type_pari not in M.MARCHES and type_pari != M.MEILLEUR:
        return {"erreur": f"Type de pari inconnu : {type_pari}. Codes possibles : {', '.join(M.MARCHES)} ou AUTO."}
    ms = _filtrer(ctx["matchs"], _dt(debut), _dt(fin), _ligues_depuis_noms(championnats))
    if exclure_equipes:
        ex = [_norm(x) for x in exclure_equipes]
        ms = [m for m in ms if not any(x in _norm(m["dom"]) or x in _norm(m["ext"]) for x in ex)]
    nb_matchs = max(1, min(20, int(nb_matchs)))
    S = M.selectionner(ms, type_pari, nb_matchs, strategie, float(proba_min), float(cote_min),
                       max_par_ligue=max(2, -(-nb_matchs // 5)), fiabilite=ctx["critique"].get("fiabilite"))
    return {"matchs_disponibles": len(ms), "nb_retenus": len(S["choix"]),
            "cote_totale": round(S["cote_totale"], 2) if S["cote_totale"] else None,
            "chance_que_tout_passe": round(S["proba_totale"], 3) if S["proba_totale"] else None,
            "selection": [{"match": f"{c['match']['dom']} - {c['match']['ext']}",
                           "championnat": ap.CHAMPIONNATS[c["match"]["div"]],
                           "coup_envoi_gmt": ap.coup_envoi_local(c["match"]["date"], c["match"]["heure"]).strftime("%Y-%m-%d %H:%M"),
                           "pari": M.MARCHES[c["code"]]["nom"], "proba": round(c["p"], 3), "cote": c["cote"],
                           "source_cote": "bookmakers" if c["reelle"] else "estimée"} for c in S["choix"]]}


def outil_autocritique(ctx):
    C = ctx["critique"]
    return {"lecons": C["lecons"],
            "fiabilite_par_pari": [{"pari": l["nom"], "annonce": round(l["annonce"], 3), "reel": round(l["reel"], 3),
                                    "fois_annonce_60pct": l["choix"],
                                    "reussite_a_60pct": round(l["reussite"], 3) if l["reussite"] is not None else None}
                                   for l in C.get("marches", [])]}


def outil_types_paris(ctx):
    return {"types": [{"code": c, "nom": m["nom"], "famille": m["famille"]} for c, m in M.MARCHES.items()]
            + [{"code": "AUTO", "nom": "Meilleur pari de chaque match", "famille": "Tous"}]}


OUTILS = {
    "lister_matchs": (outil_lister_matchs, "Liste les matchs à venir analysés, avec probabilités et cotes des principaux paris. "
                      "Filtre facultatif par période (heure GMT) et par championnats.",
                      {"debut": {"type": "string", "description": "Début de période, format AAAA-MM-JJ HH:MM (GMT)"},
                       "fin": {"type": "string", "description": "Fin de période, format AAAA-MM-JJ HH:MM (GMT)"},
                       "championnats": {"type": "array", "items": {"type": "string"}, "description": "Noms de championnats, ex. Serie A, Premier League"}}),
    "fiche_match": (outil_fiche_match, "Tous les pronostics (30 types de paris) d'un match à venir, à partir du nom d'une des équipes.",
                    {"equipe": {"type": "string", "description": "Nom d'une des deux équipes"}}),
    "proposer_combine": (outil_proposer_combine, "Construit un combiné avec le moteur de l'application. "
                         "type_pari : code d'un pari (voir types_paris) ou AUTO pour le meilleur pari de chaque match. "
                         "strategie : securite, equilibre ou valeur.",
                         {"type_pari": {"type": "string"}, "nb_matchs": {"type": "integer", "minimum": 1, "maximum": 20},
                          "strategie": {"type": "string", "enum": ["securite", "equilibre", "valeur"]},
                          "proba_min": {"type": "number"}, "cote_min": {"type": "number"},
                          "debut": {"type": "string", "description": "AAAA-MM-JJ HH:MM (GMT)"},
                          "fin": {"type": "string", "description": "AAAA-MM-JJ HH:MM (GMT)"},
                          "championnats": {"type": "array", "items": {"type": "string"}},
                          "exclure_equipes": {"type": "array", "items": {"type": "string"}}}),
    "autocritique": (outil_autocritique, "Ce que l'application a appris en revérifiant ses pronostics passés : leçons, "
                     "fiabilité réelle de chaque type de pari.", {}),
    "types_paris": (outil_types_paris, "Liste des types de paris disponibles avec leur code.", {}),
}


def definitions_outils():
    return [{"name": n, "description": d, "input_schema": {"type": "object", "properties": p}}
            for n, (_, d, p) in OUTILS.items()]


def executer_outil(ctx, nom, entree):
    if nom not in OUTILS:
        return {"erreur": f"Outil inconnu : {nom}"}
    try:
        return OUTILS[nom][0](ctx, **(entree or {}))
    except TypeError as e:
        return {"erreur": f"Paramètres invalides : {e}"}


# ----------------------------------------------------------------------------- mode IA (Claude)

def consignes(ctx, preferences):
    maintenant = datetime.utcnow().strftime("%Y-%m-%d %H:%M")
    return f"""Tu es l'assistant de l'application de pronostics de football « {ctx.get('nom_app', 'Agent parieur')} ».
Tu parles français, simplement, comme un conseiller sympathique et honnête. L'utilisateur est en Côte d'Ivoire :
les heures sont en GMT (heure d'Abidjan) et les montants en F CFA.

Ton rôle : aider l'utilisateur à choisir ses paris parmi les matchs analysés par l'application. Utilise toujours
les outils pour obtenir les pronostics, construire les combinés et consulter l'autocritique : n'invente jamais un
match, une probabilité ou une cote. Si l'utilisateur demande « les mêmes paris que tout à l'heure », reprends les
critères de la conversation. Quand tu proposes un combiné, donne pour chaque match le pari, la probabilité, la cote
(en précisant si elle est estimée), puis la cote totale et la vraie chance que tout passe.

Règles : aucun pronostic n'est garanti. Rappelle la chance réelle de réussite d'un combiné, surtout au-delà de
3 matchs. Si un type de pari est un point faible selon l'autocritique, dis-le. N'encourage jamais à miser plus,
à emprunter ou à « se refaire ». Si l'utilisateur semble en difficulté avec le jeu, oriente-le vers la page
Jeu responsable. Le service est réservé aux majeurs.

Date et heure actuelles (GMT) : {maintenant}.
Préférences connues de l'utilisateur : {json.dumps(preferences, ensure_ascii=False) if preferences else 'aucune pour le moment'}."""


def repondre_ia(cle_api, historique, question, ctx, preferences, max_tours=8):
    """historique : liste de messages au format API (modifiée sur place, en ajout seulement).
    Renvoie (texte de la réponse, liste des outils utilisés)."""
    import anthropic

    client = anthropic.Anthropic(api_key=cle_api)
    historique.append({"role": "user", "content": question})
    outils_utilises = []
    for _ in range(max_tours):
        rep = client.beta.messages.create(
            model=MODELE_IA, max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
            system=consignes(ctx, preferences), tools=definitions_outils(), messages=historique)
        historique.append({"role": "assistant", "content": rep.content})
        if rep.stop_reason == "refusal":
            return "Je ne peux pas répondre à cette demande. Pose-moi une question sur les matchs ou les paris.", outils_utilises
        if rep.stop_reason != "tool_use":
            return "\n".join(b.text for b in rep.content if b.type == "text").strip(), outils_utilises
        resultats = []
        for b in rep.content:
            if b.type == "tool_use":
                outils_utilises.append(b.name)
                res = executer_outil(ctx, b.name, b.input)
                resultats.append({"type": "tool_result", "tool_use_id": b.id,
                                  "content": json.dumps(res, ensure_ascii=False, default=str),
                                  "is_error": "erreur" in res})
        historique.append({"role": "user", "content": resultats})
    return "Je n'ai pas réussi à terminer ma réponse. Peux-tu reformuler ta demande ?", outils_utilises


# ----------------------------------------------------------------------------- mode intégré (sans clé)

def _norm(s):
    s = unicodedata.normalize("NFD", str(s).lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


MOTS_PARIS = [
    (r"les deux (equipes )?(ne )?marquent pas|pas les deux|btts non", "NBTTS"),
    (r"les deux (equipes )?marquent et (plus de )?2[,.]5|btts.*(over|plus)", "BTTS&O25"),
    (r"les deux (equipes )?marquent|btts|ldm", "BTTS"),
    (r"double chance.*(dom|1x)|domicile ou nul|1x", "1X"),
    (r"double chance.*(ext|x2)|exterieur ou nul|x2", "X2"),
    (r"pas de nul|sans nul", "12"),
    (r"victoire (a |de l'equipe a )?domicile|equipe a domicile gagne", "1"),
    (r"victoire (a l'|de l'equipe a l')?exterieur|equipe a l'exterieur gagne", "2"),
    (r"match nul|\bnul\b", "X"),
    (r"handicap.*\+ ?1[,.]5.*dom", "HD+15"), (r"handicap.*\+ ?1[,.]5.*ext", "HE+15"),
    (r"handicap.*-? ?1[,.]5.*ext", "HE-15"), (r"handicap", "HD-15"),
]
for _n in (0.5, 1.5, 2.5, 3.5, 4.5):
    _k = int(_n)
    if _n > 0.5:
        MOTS_PARIS.insert(0, (rf"(moins de|under) ?{_k}[,.]5", f"U{_k}5"))
    MOTS_PARIS.insert(0, (rf"(plus de|over|\+) ?{_k}[,.]5", f"O{_k}5"))
# paris combinés en premier (sinon « plus de 1,5 » serait reconnu seul)
MOTS_PARIS[:0] = [
    (r"les deux (equipes )?marquent et (plus de )?2[,.]5", "BTTS&O25"),
    (r"(domicile ou nul|1x) et (plus de )?1[,.]5", "1X&O15"),
    (r"(exterieur ou nul|x2) et (plus de )?1[,.]5", "X2&O15"),
    (r"domicile gagne et (plus de )?1[,.]5", "1&O15"),
    (r"exterieur gagne et (plus de )?1[,.]5", "2&O15"),
]


def comprendre(question, dernier=None):
    """Extrait les critères d'une demande en langage courant."""
    q = _norm(question)
    crit = dict(dernier or {"type_pari": "O25", "nb_matchs": 5, "strategie": "securite"})
    crit["trop_demande"] = False
    if re.search(r"meme|pareil|encore|autre", q) and dernier:
        if re.search(r"autre", q):
            crit["exclure"] = list(set(crit.get("exclure", []) + crit.get("derniers_matchs", [])))
    for motif, code in MOTS_PARIS:
        if re.search(motif, q):
            crit["type_pari"] = code
            break
    else:
        if re.search(r"meilleur|n'importe|tous types|peu importe|melange", q):
            crit["type_pari"] = M.MEILLEUR
    m = re.search(r"(\d+)\s*(matchs?|equipes?|selections?|rencontres?)", q)
    if m:
        crit["nb_matchs"] = max(1, min(20, int(m.group(1))))
        crit["trop_demande"] = int(m.group(1)) > 20
    if re.search(r"sur|securi|prudent|fiable|safe", q):
        crit["strategie"] = "securite"
    if re.search(r"grosse cote|meilleures? cotes?|equilibr|rentable", q):
        crit["strategie"] = "equilibre"
    if re.search(r"valeur|value", q):
        crit["strategie"] = "valeur"
    aujourd = datetime.utcnow().date()
    jour = None
    if "apres-demain" in q or "apres demain" in q:
        jour = aujourd + timedelta(days=2)
    elif "demain" in q:
        jour = aujourd + timedelta(days=1)
    elif re.search(r"aujourd|ce soir|cet apres|ce matin", q):
        jour = aujourd
    elif re.search(r"week-?end", q):
        sam = aujourd + timedelta(days=(5 - aujourd.weekday()) % 7)
        crit["debut"], crit["fin"] = datetime.combine(sam, time(0)), datetime.combine(sam + timedelta(days=1), time(23, 59))
    jours_sem = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
    for i, js in enumerate(jours_sem):
        if js in q:
            jour = aujourd + timedelta(days=(i - aujourd.weekday()) % 7)
    if jour:
        crit["debut"], crit["fin"] = datetime.combine(jour, time(0)), datetime.combine(jour, time(23, 59))
    h = re.search(r"(apres|a partir de|des|depuis)\s*(\d{1,2})\s*h(\d{2})?", q)
    if h:
        base = (crit.get("debut") or datetime.combine(aujourd, time(0))).date()
        crit["debut"] = datetime.combine(base, time(int(h.group(2)) % 24, int(h.group(3) or 0)))
        crit.setdefault("fin", datetime.combine(base, time(23, 59)))
    h2 = re.search(r"(avant|jusqu'a|jusqu a)\s*(\d{1,2})\s*h(\d{2})?", q)
    if h2:
        base = (crit.get("debut") or datetime.combine(aujourd, time(0))).date()
        crit["fin"] = datetime.combine(base, time(int(h2.group(2)) % 24, int(h2.group(3) or 0)))
    if "ce soir" in q and not h:
        crit["debut"] = datetime.combine(aujourd, time(18))
    return crit


def repondre_local(question, ctx, dernier=None):
    """Renvoie (texte, critères retenus)."""
    q = _norm(question)
    if re.search(r"autocritique|appris|fiab|erreur|reussite|point faible|confiance", q):
        C = ctx["critique"]
        return "Voici ce que j'ai appris en revérifiant mes pronostics :\n\n" + "\n".join(f"- {l}" for l in C["lecons"]), dernier
    if re.search(r"types? de paris|quels paris|liste des paris", q):
        return "Je sais pronostiquer : " + ", ".join(m["nom"] for m in M.MARCHES.values()) + \
               ". Tu peux aussi demander « le meilleur pari de chaque match ».", dernier
    if re.search(r"^(bonjour|salut|bonsoir|hello|coucou)\b", q) and len(q) < 25:
        return ("Bonjour ! Dis-moi ce que tu cherches, par exemple : « 4 matchs plus de 2,5 buts demain après 18h », "
                "« un combiné sûr de 3 matchs double chance ce week-end » ou « les mêmes paris mais d'autres matchs »."), dernier
    crit = comprendre(question, dernier)
    debut, fin = crit.get("debut"), crit.get("fin")
    res = outil_proposer_combine(ctx, crit["type_pari"], crit["nb_matchs"], crit["strategie"], 0.6, 1.2,
                                 debut.strftime("%Y-%m-%d %H:%M") if debut else None,
                                 fin.strftime("%Y-%m-%d %H:%M") if fin else None,
                                 exclure_equipes=crit.get("exclure"))
    crit["derniers_matchs"] = [s["match"].split(" - ")[0] for s in res.get("selection", [])]
    periode = (f" entre le {debut:%d/%m %H:%M} et le {fin:%d/%m %H:%M} (GMT)" if debut and fin else "")
    nom = "meilleur pari de chaque match" if crit["type_pari"] == M.MEILLEUR else M.MARCHES[crit["type_pari"]]["nom"]
    if not res.get("selection"):
        return (f"Je n'ai trouvé aucun match qui convienne pour « {nom} »{periode}. Essaie une autre période, "
                "un autre type de pari ou moins de matchs."), crit
    lignes = [f"Voici ma proposition : **{nom}**, {res['nb_retenus']} match(s), stratégie "
              f"{ {'securite': 'Sécurité', 'equilibre': 'Équilibré', 'valeur': 'Valeur'}[crit['strategie']] }{periode}.", ""]
    for i, s in enumerate(res["selection"], 1):
        est = "" if s["source_cote"] == "bookmakers" else " (cote estimée)"
        lignes.append(f"{i}. **{s['match']}** ({s['championnat'].split(' - ')[1]}, {s['coup_envoi_gmt'][8:10]}/{s['coup_envoi_gmt'][5:7]} "
                      f"à {s['coup_envoi_gmt'][11:]}) : {s['pari']}, proba {s['proba']:.0%}, cote {s['cote']:.2f}{est}")
    lignes += ["", f"Cote totale **{res['cote_totale']:.2f}**, chance que tout passe **{res['chance_que_tout_passe']:.0%}**."]
    if res["nb_retenus"] < crit["nb_matchs"]:
        lignes.append(f"Je n'ai trouvé que {res['nb_retenus']} match(s) assez sûrs sur {crit['nb_matchs']} demandés "
                      f"({res['matchs_disponibles']} match(s) dans la période). Pour en avoir plus, élargis la période "
                      "(« cette semaine ») ou choisis un pari plus courant.")
    if crit.pop("trop_demande", False):
        lignes.append("Un combiné va jusqu'à 20 matchs maximum : j'en ai donc cherché 20.")
    fiab = ctx["critique"].get("fiabilite", {})
    if crit["type_pari"] in fiab and fiab[crit["type_pari"]] is not None and fiab[crit["type_pari"]] < 0:
        lignes.append("Attention : d'après mon autocritique, ce type de pari est un de mes points faibles en ce moment.")
    lignes.append("Tu peux me dire « les mêmes paris mais d'autres matchs », changer le nombre de matchs ou le jour.")
    return "\n".join(lignes), crit
