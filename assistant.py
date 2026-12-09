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
import math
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
    S = M.selectionner(ms, type_pari, int(nb_matchs), strategie, float(proba_min), float(cote_min),
                       max_par_ligue=99 if championnats else 2, fiabilite=ctx["critique"].get("fiabilite"))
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
                         {"type_pari": {"type": "string"}, "nb_matchs": {"type": "integer", "minimum": 1, "maximum": 15},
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

Prends la demande EXACTE de l'utilisateur : type de pari, nombre de matchs, jour, heure, championnats, équipes,
cote visée, mise. Commence ta réponse en reformulant en une ligne ce que tu as compris. Si la demande est possible,
respecte chaque critère. Si elle ne l'est pas (pas assez de matchs, cote inatteignable, équipe qui ne joue pas...),
dis-le clairement et explique pourquoi, puis propose la meilleure alternative (la plus proche de la demande : autre
jour proche, pari voisin plus sûr, moins de matchs...) et une ou deux autres options en une ligne chacune.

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
# Sans IA, l'assistant lit la demande avec des règles : il en extrait chaque critère (type de
# pari, nombre de matchs, jour, heure, championnats, équipes, cote visée, mise...), cherche le
# combiné qui respecte EXACTEMENT ces critères, et s'il n'existe pas, il dit pourquoi et propose
# les alternatives les plus proches (« option 1 », « option 2 »... pour les voir en détail).

def _norm(s):
    s = unicodedata.normalize("NFD", str(s).lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return s.replace("’", "'").replace("œ", "oe")


NB_MOTS = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8,
           "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "treize": 13, "quatorze": 14, "quinze": 15,
           "seize": 16, "vingt": 20}
NUM = r"(\d{1,2}|" + "|".join(sorted(NB_MOTS, key=len, reverse=True)) + r")"
MOIS = ["janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet", "aout", "septembre", "octobre",
        "novembre", "decembre"]
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MAX_MATCHS = 15
HORIZON_JOURS = 10  # la page Assistant analyse les matchs des 10 prochains jours


def _num(t):
    return int(t) if t.isdigit() else NB_MOTS[t]


def _nom_pari(code):
    return "meilleur pari de chaque match" if code == M.MEILLEUR else M.MARCHES[code]["nom"]


def _noms_paris(codes):
    if len(codes) == 1:
        return _nom_pari(codes[0])
    if set(codes) == {"1", "2"}:
        return "victoire d'une des deux équipes"
    if set(codes) == {"1X", "X2", "12"}:
        return "double chance (la meilleure des trois)"
    return " ou ".join(_nom_pari(c) for c in codes)


# Types de paris : (motif, codes). L'ordre compte : les formulations précises passent d'abord
# et le texte reconnu est « consommé » pour ne pas être relu par un motif plus général.
_P_OU = r"(plus de |over |\+ ?|o)?"
MOTIFS_PARIS = [
    (r"(les )?(deux|2) (equipes )?marquent et (il y a )?" + _P_OU + r"(2\.5|3 buts)", ["BTTS&O25"]),
    (r"\b(btts|gg|goal ?goal|bts) ?(et|&|\+|/) ?" + _P_OU + r"2\.5", ["BTTS&O25"]),
    (r"(\b1x|domicile ou nul) ?(et|&|\+) ?" + _P_OU + r"1\.5", ["1X&O15"]),
    (r"(\bx2|exterieur ou nul) ?(et|&|\+) ?" + _P_OU + r"1\.5", ["X2&O15"]),
    (r"(victoire (a |de l'equipe a )?domicile|domicile gagne) ?(et|&|\+) ?" + _P_OU + r"1\.5", ["1&O15"]),
    (r"(victoire (a l'|de l'equipe a l')?exterieur|exterieur gagne) ?(et|&|\+) ?" + _P_OU + r"1\.5", ["2&O15"]),
    (r"handicap ?(exterieur|2) ?\+ ?1\.5|handicap ?\+ ?1\.5 ?(exterieur|2)", ["HE+15"]),
    (r"handicap ?(domicile|1)? ?\+ ?1\.5( ?(domicile|1))?", ["HD+15"]),
    (r"handicap ?(exterieur|2) ?- ?1\.5|handicap ?- ?1\.5 ?(exterieur|2)|exterieur gagne (de|par|avec) (2|deux) buts", ["HE-15"]),
    (r"handicap ?(domicile|1)? ?- ?1\.5( ?(domicile|1))?|domicile gagne (de|par|avec) (2|deux) buts", ["HD-15"]),
    (r"\bhandicaps?\b", ["HD-15", "HE-15"]),
    (r"(les )?(deux|2) (equipes )?ne marquent pas|pas les (deux|2) (equipes )?(qui )?marquent|\b(btts|gg) ?(non|no)\b"
     r"|\bno ?goal\b|\bng\b|une des (deux )?equipes ne marque pas", ["NBTTS"]),
    (r"(qui )?marquent (toutes |tous )?les (deux|2)|(les )?(deux|2) (equipes )?(qui )?marquent|\bbtts\b|\bgoal ?goal\b|\bgg\b|\bldem\b|\bbts\b|\bbtts oui\b", ["BTTS"]),
    (r"domicile marque (au moins )?(2|deux) buts|domicile (marque )?(plus de|over) 1\.5", ["D15"]),
    (r"exterieur marque (au moins )?(2|deux) buts|exterieur (marque )?(plus de|over) 1\.5", ["E15"]),
    (r"(l'equipe a |equipe a |equipe de |l'equipe de )?domicile marque", ["D05"]),
    (r"(l'equipe a l'|equipe a l'|equipe de l'|l'equipe de l')?exterieur marque", ["E05"]),
    (r"(plus de|over|au-?dessus de|\+|\bo) ?([0-4])\.5", "O"),
    (r"(moins de|under|en dessous de|\bu|-) ?([1-4])\.5", "U"),
    (r"au moins ([1-5]) buts?|([1-5]) buts? (ou plus|et plus|minimum|au moins)|minimum ([1-5]) buts?", "Omin"),
    (r"moins de ([2-5]) buts", "Umoins"),
    (r"(pas plus de|maximum|max|au plus) ([1-4]) buts", "Umax"),
    (r"double chance ?(1x|domicile)|\b1x\b|domicile ou (match )?nul|nul ou domicile|domicile ne perd pas", ["1X"]),
    (r"double chance ?(x2|exterieur)|\bx2\b|exterieur ou (match )?nul|nul ou exterieur|exterieur ne perd pas", ["X2"]),
    (r"double chance ?12|pas de (match )?nul|sans (match )?nul|\bpas nul\b", ["12"]),
    (r"double chances?", ["1X", "X2", "12"]),
    (r"victoires? (a |de l'equipe a |de l'equipe |des equipes a |des equipes )?domicile|domicile gagnen?t?|\b1 sec\b", ["1"]),
    (r"victoires? (a l'|de l'equipe a l'|de l'equipe |des equipes a l'|des equipes )?exterieur|exterieur gagnen?t?"
     r"|victoires? des visiteurs|visiteurs gagnent", ["2"]),
    (r"\bmatch(s|es)? nuls?\b|\bnuls?\b|\begalites?\b", ["X"]),
    (r"meilleurs? paris?|n'importe (quel )?(type|pari)|tous (les )?types|peu importe|\bmelange|\bmix\w*|\bvaries?\b"
     r"|au choix|tout type|n'importe", [M.MEILLEUR]),
    (r"\bvictoires?\b|\bgagnants?\b|\bvainqueurs?\b|\bfavoris?\b|\b1x2\b", ["1", "2"]),
    (r"\bover\b|plus de buts|beaucoup de buts|\bfestival|matchs? ouverts?", ["O25"]),
    (r"\bunder\b|peu de buts|matchs? fermes?", ["U25"]),
]

# Championnats : (motif, codes). Même principe (les noms longs d'abord).
MOTIFS_LIGUES = [
    (r"ligue des champions|champions league|\bldc\b|\bc1\b", ["CL"]),
    (r"europa league|ligue europa|\bc3\b", ["EL"]),
    (r"coupes? d'europe|coupes? europeennes?", ["CL", "EL"]),
    (r"(5|cinq) grands championnats|grands championnats|top ?5|big ?5", ["E0", "SP1", "I1", "D1", "F1"]),
    (r"championship (ecoss\w*|d'ecosse)|d2 ecoss\w*", ["SC1"]),
    (r"league one (ecoss\w*|d'ecosse)", ["SC2"]),
    (r"league two (ecoss\w*|d'ecosse)", ["SC3"]),
    (r"premiership|\becoss\w*|\becosse\b|scottish", ["SC0"]),
    (r"premier league|\bepl\b|\bangleterre\b|\banglais\w*|\bpl\b", ["E0"]),
    (r"championship|d2 anglaise", ["E1"]),
    (r"league one", ["E2"]),
    (r"league two", ["E3"]),
    (r"national league", ["EC"]),
    (r"(2\.? ?|deuxieme )bundesliga|bundesliga 2|d2 allemande", ["D2"]),
    (r"bundesliga|allemagne|\ballemand\w*", ["D1"]),
    (r"serie b|d2 italienne", ["I2"]),
    (r"serie a|\bitalie\b|\bitalien\w*|calcio", ["I1"]),
    (r"segunda|liga 2|d2 espagnole", ["SP2"]),
    (r"liga portugal|liga nos|\bportugal\b|\bportugais\w*", ["P1"]),
    (r"\bla ?liga\b|\bliga\b|espagne|\bespagnol\w*", ["SP1"]),
    (r"ligue 2|\bl2\b|d2 francaise", ["F2"]),
    (r"ligue 1|\bl1\b|\bfrance\b|\bfrancais\w*", ["F1"]),
    (r"eredivisie|pays-?bas|hollande|\bhollandais\w*|neerlandais\w*", ["N1"]),
    (r"belgique|\bbelges?\b|pro league|jupiler", ["B1"]),
    (r"turquie|\bturcs?\b|super lig", ["T1"]),
    (r"\bgrece\b|\bgrecs?\b|super league", ["G1"]),
]

# Noms français courants -> noms utilisés par les données.
ALIAS_EQUIPES = {
    "psg": "Paris SG", "paris saint-germain": "Paris SG", "paris saint germain": "Paris SG",
    "om": "Marseille", "olympique de marseille": "Marseille", "ol": "Lyon", "olympique lyonnais": "Lyon",
    "man city": "Man City", "manchester city": "Man City", "city": "Man City",
    "man united": "Man United", "man utd": "Man United", "manchester united": "Man United", "united": "Man United",
    "barcelone": "Barcelona", "barca": "Barcelona", "real": "Real Madrid", "real madrid": "Real Madrid",
    "atletico": "Ath Madrid", "atletico madrid": "Ath Madrid", "atletico de madrid": "Ath Madrid",
    "athletic bilbao": "Ath Bilbao", "bilbao": "Ath Bilbao", "seville": "Sevilla", "fc seville": "Sevilla",
    "betis": "Betis", "real betis": "Betis", "real sociedad": "Sociedad", "la real": "Sociedad",
    "bayern": "Bayern Munich", "bayern munich": "Bayern Munich", "dortmund": "Dortmund", "bvb": "Dortmund",
    "leverkusen": "Leverkusen", "francfort": "Ein Frankfurt", "eintracht francfort": "Ein Frankfurt",
    "gladbach": "M'gladbach", "monchengladbach": "M'gladbach", "cologne": "FC Koln",
    "inter": "Inter", "inter milan": "Inter", "milan": "Milan", "ac milan": "Milan", "juve": "Juventus",
    "naples": "Napoli", "rome": "Roma", "as rome": "Roma", "lazio rome": "Lazio", "florence": "Fiorentina",
    "tottenham": "Tottenham", "spurs": "Tottenham", "wolves": "Wolves", "nottingham": "Nott'm Forest",
    "nottingham forest": "Nott'm Forest", "newcastle": "Newcastle", "west ham": "West Ham",
    "sporting": "Sp Lisbon", "sporting lisbonne": "Sp Lisbon", "sporting portugal": "Sp Lisbon",
    "benfica": "Benfica", "porto": "Porto", "fc porto": "Porto", "braga": "Sp Braga",
    "psv": "PSV Eindhoven", "ajax": "Ajax", "feyenoord": "Feyenoord", "galatasaray": "Galatasaray",
    "fenerbahce": "Fenerbahce", "besiktas": "Besiktas", "celtic": "Celtic", "rangers": "Rangers",
    "olympiacos": "Olympiakos", "olympiakos": "Olympiakos", "bruges": "Club Brugge", "club bruges": "Club Brugge",
    "anderlecht": "Anderlecht", "saint-etienne": "St Etienne", "saint etienne": "St Etienne", "asse": "St Etienne",
}

DEFAUT = {"segments": [{"codes": ["O25"], "n": 5}], "strategie": "securite"}


def _consommer(txt, motif):
    """Cherche un motif, renvoie (liste de (début, fin, groupe)), texte où les passages trouvés sont effacés."""
    trouves = []
    for mm in re.finditer(motif, txt):
        if mm.group(0).strip():
            trouves.append(mm)
    for mm in trouves:
        txt = txt[:mm.start()] + " " * (mm.end() - mm.start()) + txt[mm.end():]
    return trouves, txt


def _paris(txt):
    """Types de paris cités : liste de (position, codes), texte sans ces passages."""
    out = []
    for motif, codes in MOTIFS_PARIS:
        trouves, txt = _consommer(txt, motif)
        for mm in trouves:
            if codes == "O":
                c = [f"O{mm.group(2)}5"]
            elif codes == "U":
                c = [f"U{mm.group(2)}5"]
            elif codes == "Omin":
                k = int(next(g for g in mm.groups()[:1] + mm.groups()[1:2] + mm.groups()[3:4] if g))
                c = [f"O{k - 1}5"]
            elif codes == "Umoins":
                c = [f"U{int(mm.group(1)) - 1}5"]
            elif codes == "Umax":
                c = [f"U{int(mm.group(2))}5"]
            else:
                c = list(codes)
            c = [x for x in c if x in M.MARCHES or x == M.MEILLEUR]
            if c:
                out.append((mm.start(), c))
    out.sort(key=lambda x: x[0])
    return out, txt


def _ligues(txt):
    inclus, exclus = set(), set()
    for motif, codes in MOTIFS_LIGUES:
        trouves, txt = _consommer(txt, motif)
        for mm in trouves:
            avant = txt[max(0, mm.start() - 18):mm.start()]
            (exclus if re.search(r"\b(sans|sauf|pas (de|la|le|les)?|hors|exclu\w*|evit\w*|autre que)\s*(la |le |les |l')?$",
                                 avant) else inclus).update(codes)
    return inclus, exclus, txt


def _equipes_connues(ctx):
    noms = {}
    for m in ctx["matchs"]:
        for e in (m["dom"], m["ext"]):
            n = _norm(e)
            if len(n) >= 3:
                noms[n] = e
    presentes = set(noms.values())
    for a, cible in ALIAS_EQUIPES.items():
        if cible in presentes and a not in noms:
            noms[a] = cible
    return noms


def _equipes(txt, ctx):
    """Équipes citées : liste de dicts {equipe, exclue, pari (win / dc / None), pos}, texte sans elles."""
    noms = _equipes_connues(ctx)
    out = []
    for n in sorted(noms, key=len, reverse=True):
        trouves, txt = _consommer(txt, r"(?<![a-z])" + re.escape(n) + r"(?![a-z])")
        for mm in trouves:
            avant = txt[max(0, mm.start() - 22):mm.start()]
            apres = txt[mm.end():mm.end() + 26]
            e = {"equipe": noms[n], "pos": mm.start(), "pari": None,
                 "exclue": bool(re.search(r"\b(sans|sauf|pas|hors|exclu\w*|evit\w*|autre que|retire\w*|enleve\w*|ni)\s*(de |du |d'|le |la |les |l')?$", avant)),
                 "dans_total": bool(re.search(r"\b(dont|avec|incluant|y compris|inclus|parmi)\b", txt[max(0, mm.start() - 30):mm.start()]))}
            if re.match(r"\s*(ou (match )?nul|ne perd pas|ne perde pas)", apres) or re.search(r"(nul ou|double chance)\s*(de |du |d'|pour )?$", avant):
                e["pari"] = "dc"
            elif re.match(r"\s*(gagne\w*|l'emporte|bat\b|victorieux|vainqueur|s'impose)", apres) or \
                    re.search(r"(victoire|gagner|vainqueur|succes)\s*(de |du |d'|pour |des )?$", avant):
                e["pari"] = "win"
            out.append(e)
            debut = mm.start() - len(re.search(r"(victoire|gagner|vainqueur|succes|nul ou|double chance)?\s*(de |du |d'|pour |des )?$", avant).group(0) or "")
            fin = mm.end() + len(re.match(r"(\s*(ou (match )?nul|ne perd pas|ne perde pas|gagne\w*|l'emporte|bat\b|victorieux|vainqueur|s'impose))?", apres).group(0))
            txt = txt[:max(0, debut)] + " " * (fin - max(0, debut)) + txt[fin:]
    out.sort(key=lambda x: x["pos"])
    return out, txt


def _match_de(ctx, equipe):
    for m in ctx["matchs"]:
        if equipe in (m["dom"], m["ext"]):
            return m
    return None


def _jour_mois(j, mo, an, auj):
    try:
        d = date(an or auj.year, mo, j)
    except ValueError:
        return None
    if not an and d < auj - timedelta(days=60):
        d = date(d.year + 1, mo, j)
    return d


def _heure(h, mi):
    return time(int(h) % 24, int(mi or 0))


def _periode(q, maintenant):
    """Renvoie (début, fin, texte lisible) ou (None, None, None) si aucune période n'est citée."""
    auj = maintenant.date()
    jour, d1, d2, lib = None, None, None, None
    if re.search(r"apres-? ?demain", q):
        jour, lib = auj + timedelta(days=2), "après-demain"
    elif re.search(r"\bdemain\b", q):
        jour, lib = auj + timedelta(days=1), "demain"
    elif re.search(r"aujourd|ce soir|cet apres-?midi|ce matin|\bce jour\b|\bauj\b|tout a l'heure|cette nuit", q):
        jour, lib = auj, "aujourd'hui"
    mm = re.search(r"dans (\d{1,2}|" + "|".join(NB_MOTS) + r") jours?", q)
    if mm and not jour:
        jour = auj + timedelta(days=_num(mm.group(1)))
    mm = re.search(r"(les|des|sur les|dans les|pour les) (\d{1,2}|" + "|".join(NB_MOTS) + r") (prochains )?jours", q)
    if mm and not jour:
        n = _num(mm.group(2))
        d1, d2, lib = auj, auj + timedelta(days=max(0, n - 1)), f"les {n} prochains jours"
    mm = re.search(r"(dans les|les|des|sur les|pour les|prochaines?) (\d{1,3}) ?h(eures)?\b", q)
    if mm and int(mm.group(2)) > 3:
        return maintenant, maintenant + timedelta(hours=int(mm.group(2))), f"les {mm.group(2)} prochaines heures"
    for i, js in enumerate(JOURS):
        if re.search(rf"\b{js}\b", q):
            ecart = (i - auj.weekday()) % 7
            if re.search(rf"{js} prochain", q) and ecart == 0:
                ecart = 7
            jour, lib = auj + timedelta(days=ecart), js
    if re.search(r"week ?-?end|\bwe\b", q):
        sam = auj + timedelta(days=(5 - auj.weekday()) % 7) if auj.weekday() != 6 else auj
        dim = sam + timedelta(days=1) if sam.weekday() == 5 else sam
        d1, d2, lib, jour = sam, dim, "ce week-end", None
    if re.search(r"cette semaine", q):
        d1, d2, lib, jour = auj, auj + timedelta(days=6 - auj.weekday()), "cette semaine", None
    if re.search(r"semaine prochaine", q):
        lun = auj + timedelta(days=7 - auj.weekday())
        d1, d2, lib, jour = lun, lun + timedelta(days=6), "la semaine prochaine", None
    mm = re.search(r"\b(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?\b", q)
    if mm:
        an = int(mm.group(3)) if mm.group(3) else None
        an = an + 2000 if an and an < 100 else an
        d = _jour_mois(int(mm.group(1)), int(mm.group(2)), an, auj)
        if d:
            jour, lib = d, None
    mm = re.search(r"\b(\d{1,2}|1er) (" + "|".join(MOIS) + r")\b", q)
    if mm:
        d = _jour_mois(1 if mm.group(1) == "1er" else int(mm.group(1)), MOIS.index(mm.group(2)) + 1, None, auj)
        if d:
            jour, lib = d, None
    elif not jour and not d1:
        mm = re.search(r"\b(le|du|pour le|ce) (\d{1,2})\b(?! ?(h|:|\d|matchs?|match|equipes?|%|buts?|selections?|paris?|jours?|f\b|fcfa))", q)
        if mm and 1 <= int(mm.group(2)) <= 31:
            j = int(mm.group(2))
            d = _jour_mois(j, auj.month, None, auj)
            if d and d < auj:
                mo = auj.month % 12 + 1
                d = _jour_mois(j, mo, auj.year + (1 if mo == 1 else 0), auj)
            if d:
                jour, lib = d, None
    # heures
    h_deb = h_fin = None
    H = r"(\d{1,2}) ?(?:h|:|heures?)(?: ?(\d{2}))?"
    mm = re.search(r"entre " + H + r" et " + H, q)
    if mm:
        h_deb, h_fin = _heure(mm.group(1), mm.group(2)), _heure(mm.group(3), mm.group(4))
    else:
        mm = re.search(r"(apres|a partir de|des|depuis|plus tard que|au-dela de) " + H, q)
        if mm:
            h_deb = _heure(mm.group(2), mm.group(3))
        mm = re.search(r"(avant|jusqu'a|jusqu a|au plus tard a|pas apres) " + H, q)
        if mm:
            h_fin = _heure(mm.group(2), mm.group(3))
        mm = re.search(r"(?<![a-z])(a|vers|pour|de) " + H, q)
        if not mm and h_deb is None and h_fin is None:
            mm = re.search(r"(?<![a-z\d])()(\d{1,2}) ?h(?: ?(\d{2}))?\b", q)
        if mm and h_deb is None and h_fin is None and int(mm.group(2)) < 24:
            base = datetime.combine(auj, _heure(mm.group(2), mm.group(3)))
            h_deb, h_fin = (base - timedelta(minutes=30)).time(), (base + timedelta(minutes=59)).time()
    if h_deb is None and h_fin is None:
        if re.search(r"\bsoir\b|soiree|ce soir|\bnuit\b|nocturne", q):
            h_deb = time(18)
        elif re.search(r"apres-?midi|aprem", q):
            h_deb, h_fin = time(12), time(17, 59)
        elif re.search(r"\bmatin\b|matinee", q):
            h_fin = time(11, 59)
        elif re.search(r"\bmidi\b", q):
            h_deb, h_fin = time(11, 30), time(14)
    if jour is None and d1 is None and (h_deb or h_fin):
        jour, lib = auj, "aujourd'hui"
    if jour is not None:
        d1 = d2 = jour
    if d1 is None:
        return None, None, None
    debut = datetime.combine(d1, h_deb or time(0))
    fin = datetime.combine(d2, h_fin or time(23, 59))
    if not lib:
        lib = f"{JOURS[d1.weekday()]} {d1:%d/%m}" if d1 == d2 else f"du {d1:%d/%m} au {d2:%d/%m}"
    elif d1 == d2 and lib in ("demain", "après-demain", "aujourd'hui") or lib in JOURS:
        lib = f"{lib} {d1:%d/%m}"
    if h_deb and h_fin:
        lib += f" entre {h_deb:%H:%M} et {h_fin:%H:%M}"
    elif h_deb:
        lib += f" à partir de {h_deb:%H:%M}"
    elif h_fin:
        lib += f" avant {h_fin:%H:%M}"
    return debut, fin, lib


EST_SUITE = (r"^(et|ou|plutot|maintenant|aussi|pareil|idem|encore|change\w*|remplace\w*|mais|sinon|ok|d'accord|non|alors|"
             r"meme chose|la meme)\b|\bmemes? (paris?|chose|type|criteres|combine)|autres? matchs|d'autres|a la place"
             r"|au lieu|\bpareil\b|meme (pari|type)")


def comprendre(question, ctx, dernier=None, maintenant=None):
    """Transforme une demande en langage courant en critères précis.
    Renvoie un dict : segments [{codes, n}], strategie, debut/fin/periode, ligues, ligues_exclues,
    equipes (imposées), exclure (équipes), cote_min/cote_max (cote totale), cote_match_min, p_min, mise,
    et 'vu' : la liste de ce qui a été compris explicitement."""
    maintenant = maintenant or datetime.utcnow()
    q = _norm(question)
    q = re.sub(r"(\d),(\d)", r"\1.\2", q)
    q = re.sub(r"(\d) ?buts? et demi", r"\1.5 buts", q)
    q = re.sub(r"\s+", " ", q).strip()
    suite = bool(dernier) and bool(re.search(EST_SUITE, q))
    base = dict(dernier) if dernier else {}
    crit = {"segments": [dict(s) for s in base.get("segments", DEFAUT["segments"])],
            "strategie": base.get("strategie", DEFAUT["strategie"]), "vu": set()}
    if suite:  # on garde aussi la période, les championnats, les équipes et les cotes de la demande précédente
        for k in ("debut", "fin", "periode", "ligues", "ligues_exclues", "equipes", "exclure", "cote_min",
                  "cote_max", "cote_match_min", "p_min", "mise"):
            if k in base:
                crit[k] = base[k]
    if dernier and re.search(r"autres? matchs|d'autres|change\w* (les|de) matchs|nouveaux matchs", q):
        crit["exclure"] = sorted(set(base.get("exclure", [])) | set(base.get("derniers_matchs", [])))
        crit["vu"].add("autres")

    txt = q
    eqs, txt = _equipes(txt, ctx)
    ligues, ligues_ex, txt = _ligues(txt)
    paris, txt = _paris(txt)

    # nombre(s) de matchs
    U = r"(?:bons? |petits? |gros )?(?:matchs?|matches|equipes?|selections?|rencontres?|paris|pronos?|pronostics?|evenements?|events?|jeux|cotes)\b"
    comptes = {mm.start(1): _num(mm.group(1)) for mm in re.finditer(r"\b" + NUM + r" " + U, txt)}
    for mm in re.finditer(r"(combine|ticket|coupon|multiple|accumulateur)s? (de|a|avec) " + NUM + r"\b(?! ?(h|:|%|f\b|fcfa|\.))", txt):
        comptes[mm.start(3)] = _num(mm.group(3))
    comptes = sorted(comptes.items())
    if re.search(r"\b(un seul match|match unique|pari simple|un simple|en simple)\b", txt):
        comptes = [(0, 1)]

    # segments : « 2 matchs over 2,5 et 3 matchs les deux marquent »
    segments = None
    if len(comptes) >= 2 and len(paris) >= 2:
        segs = []
        for i, (pos, n) in enumerate(comptes):
            fin_seg = comptes[i + 1][0] if i + 1 < len(comptes) else len(txt)
            dedans = [c for p, c in paris if pos <= p < fin_seg]
            if not dedans and i == 0:
                dedans = [c for p, c in paris if p < pos][-1:]
            if dedans:
                segs.append({"codes": dedans[0], "n": n})
        if len(segs) == len(comptes) and len(segs) >= 2:
            segments = segs
    if segments:
        crit["segments"] = segments
        crit["vu"] |= {"pari", "nombre"}
    else:
        codes = []
        for _, c in paris:
            codes += [x for x in c if x not in codes]
        if paris:
            crit["vu"].add("pari")
        if comptes:
            crit["vu"].add("nombre")
        n = (sum(n for _, n in comptes) if len(comptes) > 1 and re.search(r"\+|\bplus\b", txt)
             else comptes[-1][1] if comptes else None)
        ancien = crit["segments"]
        total_ancien = sum(x["n"] for x in ancien)
        if codes:
            crit["segments"] = [{"codes": codes, "n": n or total_ancien}]
        elif n:
            crit["segments"] = [{"codes": ancien[0]["codes"] if len(ancien) == 1 else DEFAUT["segments"][0]["codes"], "n": n}]
    crit["n_demande"] = sum(s["n"] for s in crit["segments"])

    # stratégie
    if re.search(r"\b(securi\w*|prudent\w*|fiables?|safe|sans risque|tranquille|surs|sures|plus sur|tres sur|assure\w*|banker|solides?)\b"
                 r"|\bsure?\b(?! (\d|les?|la|des|une?|ce|cette|mes|tes|ses|l'))", txt):
        crit["strategie"] = "securite"; crit["vu"].add("strategie")
    if re.search(r"equilibr\w*|rentable|bonnes? cotes?|grosses? cotes?|cotes? elevees?|risque\w*|audacieu\w*|\bose\b", txt):
        crit["strategie"] = "equilibre"; crit["vu"].add("strategie")
    if re.search(r"\bvalue\b|\bvaleur\b|bookmakers? se trompent", txt):
        crit["strategie"] = "valeur"; crit["vu"].add("strategie")

    # cotes
    C = r"(\d+(?:\.\d+)?)"
    mm = re.search(r"cotes? (?:totales? |globales? |finales? |du ticket |du combine )?entre " + C + r" et " + C, txt)
    if mm:
        crit["cote_min"], crit["cote_max"] = float(mm.group(1)), float(mm.group(2)); crit["vu"].add("cote")
    else:
        for mm in re.finditer(r"cotes? (totales? |globales? |finales? |du ticket |du combine |de |a |d'environ |environ |autour de "
                              r"|minimum |minimale |min |mini |au moins |superieure a |plus de |>=? ?|vers |maximum |maximale |max "
                              r"|pas plus de |moins de |inferieure a |<=? ?|proche de |d'au moins |de plus de )*" + C
                              + r"(?! ?(matchs?|matches|equipes?|selections?|rencontres?|paris|jours?|h\b|%))"
                              + r"( par match| chacun\w*| pour chaque| minimum par match| chaque)?"
                              + r"( minimum| min\b| au moins| ou plus| et plus| maximum| max\b| au plus)?", txt):
            v = float(mm.group(2))
            mods = mm.group(0)
            if mm.group(4):
                crit["cote_match_min"] = v
            elif re.search(r"minimum|minimale|min\b|mini\b|au moins|superieure|plus de|>", mods):
                crit["cote_min"], crit["cote_max"] = v, None
            elif re.search(r"maximum|maximale|max\b|pas plus|moins de|inferieure|<", mods):
                crit["cote_min"], crit["cote_max"] = None, v
            else:
                crit["cote_min"], crit["cote_max"] = v * 0.9, v * 1.35
            crit["cote_vise"] = v
            crit["vu"].add("cote")
        mm = re.search(r"\b" + C + r" (de cote|en cote)\b", txt)
        if mm:
            v = float(mm.group(1)); crit["cote_min"], crit["cote_max"], crit["cote_vise"] = v * 0.9, v * 1.35, v
            crit["vu"].add("cote")
    mm = re.search(r"(\d{2,3}) ?%", txt)
    if mm and 30 <= int(mm.group(1)) <= 99:
        crit["p_min"] = int(mm.group(1)) / 100; crit["vu"].add("proba")
    mm = re.search(r"(\d[\d .]{0,9}\d|\d) ?(f|fcfa|francs?|cfa|xof|f cfa)\b", txt) or \
        re.search(r"(?:mise|miser|je mets?|parier|budget)( de| avec)? (\d[\d .]{0,9}\d|\d)", txt)
    if mm:
        brut = mm.group(1) if mm.re.pattern.startswith("(\\d") else mm.group(2)
        try:
            crit["mise"] = int(re.sub(r"[ .]", "", brut)); crit["vu"].add("mise")
        except ValueError:
            pass

    # période
    debut, fin, lib = _periode(q, maintenant)
    if debut:
        crit["debut"], crit["fin"], crit["periode"] = debut, fin, lib
        crit["vu"].add("periode")
    if ligues or ligues_ex:
        crit["ligues"], crit["ligues_exclues"] = sorted(ligues), sorted(ligues_ex)
        crit["vu"].add("ligues")
    imposees = [e for e in eqs if not e["exclue"]]
    if imposees:
        crit["equipes"] = [{"equipe": e["equipe"], "pari": e["pari"], "dans_total": e["dans_total"] or not comptes}
                           for e in imposees]
        crit["vu"].add("equipes")
    if imposees and comptes:
        crit["n_demande"] = sum(s["n"] for s in crit["segments"]) + sum(1 for e in crit["equipes"] if not e["dans_total"])
    ex = [e["equipe"] for e in eqs if e["exclue"]]
    if ex:
        crit["exclure"] = sorted(set(crit.get("exclure", [])) | set(ex)); crit["vu"].add("exclure")
    return crit


# ----------------------------------------------------------------------------- recherche du combiné

def _ko(m):
    return ap.coup_envoi_local(m["date"], m["heure"])


def _cle(strategie):
    return {"securite": lambda o: o["p"],
            "equilibre": lambda o: o["p"] * min(o["cote"], 2.4),
            "valeur": lambda o: o["valeur"] if o["valeur"] is not None else o["p"] * o["cote"] - 1.05}[strategie]


def _options(m, codes, cote_min, fiab):
    out = []
    for c in codes:
        for o in M.options_match(m, c, cote_min, False, fiab):
            if not any(x["code"] == o["code"] for x in out):
                out.append(o)
    return out


def _pool(ctx, crit, maintenant):
    """Matchs qui respectent la période, les championnats et les exclusions."""
    debut = crit.get("debut") or maintenant
    fin = crit.get("fin") or (maintenant + timedelta(days=3))
    ms = []
    ex = {_norm(e) for e in crit.get("exclure", [])}
    for m in ctx["matchs"]:
        ko = _ko(m)
        if ko < debut or ko > fin or ko < maintenant:
            continue
        if crit.get("ligues") and m["div"] not in crit["ligues"]:
            continue
        if m["div"] in crit.get("ligues_exclues", []):
            continue
        if _norm(m["dom"]) in ex or _norm(m["ext"]) in ex:
            continue
        ms.append(m)
    return ms


def _resoudre(ctx, crit, maintenant):
    """Cherche le combiné qui respecte les critères. Renvoie un dict avec choix, manque, raisons."""
    fiab = ctx["critique"].get("fiabilite") or {}
    strat = crit["strategie"]
    cle = _cle(strat)
    cote_m = max(crit.get("cote_match_min") or 1.15, 1.40 if strat == "equilibre" else 1.15)
    seuil = crit.get("p_min") or (0.6 if strat == "securite" else 0.55)
    plancher = crit.get("p_min") or crit.get("_plancher") or 0.45
    pool = _pool(ctx, crit, maintenant)
    choix, raisons, utilises = [], [], set()

    # équipes imposées
    for e in crit.get("equipes", []):
        m = _match_de(ctx, e["equipe"])
        if m is None:
            raisons.append(f"je ne trouve aucun match à venir de **{e['equipe']}** dans les {HORIZON_JOURS} prochains jours")
            continue
        if id(m) in utilises:
            continue
        cote_dc = None
        if e["pari"] == "win":
            codes = ["1" if m["dom"] == e["equipe"] else "2"]
        elif e["pari"] == "dc":
            codes = ["1X" if m["dom"] == e["equipe"] else "X2"]
        else:
            codes = crit["segments"][0]["codes"]
        opts = _options(m, codes, 1.01, None)
        if not opts:
            raisons.append(f"aucun pari « {_noms_paris(codes)} » n'est proposable sur {m['dom']} - {m['ext']}")
            continue
        o = max(opts, key=cle)
        hors = bool(crit.get("debut")) and not (crit["debut"] <= _ko(m) <= crit["fin"])
        choix.append({"match": m, **o, "impose": True, "hors_periode": hors, "faible": o["p"] < seuil, "seuil": seuil})
        utilises |= {id(m)}

    # segments
    par_ligue = {}
    for c in choix:
        par_ligue[c["match"]["div"]] = par_ligue.get(c["match"]["div"], 0) + 1
    cap = 99 if crit.get("ligues") else 2
    a_placer = max(0, crit["n_demande"] - len(choix))
    manque_seg = []
    for seg in crit["segments"]:
        n = seg["n"] if len(crit["segments"]) > 1 else a_placer
        cands = []
        for m in pool:
            if id(m) in utilises:
                continue
            opts = [o for o in _options(m, seg["codes"], cote_m, fiab) if o["p"] >= plancher]
            if opts:
                o = max(opts, key=cle)
                cands.append((o["p"] >= seuil, cle(o), m, o))
        cands.sort(key=lambda x: (x[0], x[1]), reverse=True)
        pris = 0
        for passe in (cap, 99):  # on relâche la limite par championnat seulement s'il le faut
            for bon, _, m, o in cands:
                if pris >= n:
                    break
                if id(m) in utilises or par_ligue.get(m["div"], 0) >= passe:
                    continue
                choix.append({"match": m, **o, "faible": not bon, "seuil": seuil, "segment": seg})
                utilises.add(id(m)); par_ligue[m["div"]] = par_ligue.get(m["div"], 0) + 1
                pris += 1
        if pris < n:
            manque_seg.append((seg, n, pris, len(cands)))

    res = {"choix": choix, "pool": pool, "raisons": raisons, "manque_seg": manque_seg}
    # cote totale visée : on cherche, parmi les matchs possibles, la combinaison la plus sûre dans la fourchette
    if (crit.get("cote_min") or crit.get("cote_max")) and not manque_seg and len(crit["segments"]) == 1:
        res.update(_viser_cote(ctx, crit, pool, [c for c in choix if c.get("impose")], cote_m, fiab, cle))
    _totaux(res)
    res["complet"] = not manque_seg and not raisons and res.get("cote_ok", True)
    return res


def _viser_cote(ctx, crit, pool, imposes, cote_m, fiab, cle):
    n = crit["n_demande"] - len(imposes)
    lo = math.log(crit["cote_min"]) if crit.get("cote_min") else -1e9
    hi = math.log(crit["cote_max"]) if crit.get("cote_max") else 1e9
    base_c = sum(math.log(c["cote"]) for c in imposes)
    base_p = sum(math.log(c["p"]) for c in imposes)
    pris = {id(c["match"]) for c in imposes}
    plancher = crit.get("p_min") or 0.38
    codes = crit["segments"][0]["codes"]
    items = []
    for m in pool:
        if id(m) in pris:
            continue
        opts = sorted([o for o in _options(m, codes, cote_m, fiab) if o["p"] >= plancher], key=lambda o: -o["p"])[:4]
        if opts:
            items.append((m, opts))
    if n <= 0:
        tot = base_c
        return {"cote_ok": lo <= tot <= hi}
    # programmation dynamique : (taille, tranche de log-cote) -> meilleure log-proba
    PAS = 0.04
    dp = {(0, 0): (0.0, 0.0, ())}
    for m, opts in items:
        nouv = dict(dp)
        for (k, _), (lp, lc, picks) in dp.items():
            if k >= n:
                continue
            for o in opts:
                lp2, lc2 = lp + math.log(o["p"]), lc + math.log(o["cote"])
                cle_dp = (k + 1, int(lc2 / PAS))
                if cle_dp not in nouv or nouv[cle_dp][0] < lp2:
                    nouv[cle_dp] = (lp2, lc2, picks + ((m, o),))
        dp = nouv
    finaux = [v for (k, _), v in dp.items() if k == n]
    dans = [v for v in finaux if lo <= base_c + v[1] <= hi]
    if dans:
        lp, lc, picks = max(dans, key=lambda v: v[0])
        choix = imposes + [{"match": m, **o, "faible": o["p"] < 0.5, "seuil": 0.5} for m, o in picks]
        return {"choix": choix, "cote_ok": True}
    if not finaux:
        return {"cote_ok": False}
    cmax = math.exp(base_c + max(v[1] for v in finaux))
    cmin = math.exp(base_c + min(v[1] for v in finaux))
    return {"cote_ok": False, "cote_possible": (cmin, cmax)}


def _totaux(res):
    ch = res["choix"]
    res["cote_totale"] = math.prod(c["cote"] for c in ch) if ch else None
    res["proba_totale"] = math.prod(c["p"] for c in ch) if ch else None


# ----------------------------------------------------------------------------- alternatives

VOISINS = {"O25": ["O15", "BTTS"], "O35": ["O25"], "O45": ["O35"], "O15": ["O05"], "BTTS": ["O15", "O25"],
           "BTTS&O25": ["BTTS", "O25"], "NBTTS": ["U35"], "U25": ["U35"], "U15": ["U25"], "U35": ["U45"],
           "1": ["1X"], "2": ["X2"], "X": ["1X", "X2"], "12": ["O15"], "HD-15": ["1"], "HE-15": ["2"],
           "1&O15": ["1", "1X&O15"], "2&O15": ["2", "X2&O15"], "1X&O15": ["1X"], "X2&O15": ["X2"],
           "D15": ["D05"], "E15": ["E05"], "D05": ["O15"], "E05": ["O15"]}


def _alternatives(ctx, crit, res, maintenant):
    """Variantes les plus proches de la demande, qui elles sont possibles. Liste de (libellé, crit, res)."""
    alts = []

    def essai(lib, **chg):
        c2 = {**crit, **chg}
        c2["n_demande"] = c2.pop("n_force", None) or sum(s["n"] for s in c2["segments"])
        r2 = _resoudre(ctx, c2, maintenant)
        if r2["complet"] and r2["choix"]:
            sig = tuple(sorted((x["match"]["dom"], x["code"]) for x in r2["choix"]))
            if not any(sig == a[3] for a in alts):
                alts.append((lib, c2, r2, sig))
                return True
        return False

    date_dite = "periode" in crit["vu"]
    seg_codes = crit["segments"][0]["codes"]
    # 1. même pari, période élargie
    def elargir():
        lim = maintenant + timedelta(days=HORIZON_JOURS)
        if crit.get("debut") and (not res["pool"] or crit["debut"] > lim):
            cible = crit["debut"].date()
            jours = sorted((maintenant.date() + timedelta(days=j) for j in range(HORIZON_JOURS + 1)),
                           key=lambda d: abs((d - cible).days))
            for d in jours:
                if d != cible and essai(f"même pari, le jour le plus proche avec assez de matchs ({JOURS[d.weekday()]} {d:%d/%m})",
                                        debut=datetime.combine(d, time(0)), fin=datetime.combine(d, time(23, 59)),
                                        periode=f"{JOURS[d.weekday()]} {d:%d/%m}"):
                    return
            return
        if crit.get("fin"):
            for j in (1, 2, 3):
                fin2 = crit["fin"] + timedelta(days=j)
                d2 = datetime.combine(crit["debut"].date(), time(0)) if crit.get("debut") else None
                if essai(f"même pari en allant jusqu'au {fin2:%d/%m}", fin=fin2.replace(hour=23, minute=59),
                         debut=d2, periode=f"du {(d2 or maintenant):%d/%m} au {fin2:%d/%m}"):
                    return
        else:
            essai(f"même pari sur les {HORIZON_JOURS} prochains jours", debut=maintenant,
                  fin=maintenant + timedelta(days=HORIZON_JOURS), periode=f"les {HORIZON_JOURS} prochains jours")
    # 2. pari voisin, mêmes dates
    def voisin():
        if len(crit["segments"]) == 1:
            for v in VOISINS.get(seg_codes[0], [M.MEILLEUR])[:2]:
                if v not in seg_codes and essai(f"« {_nom_pari(v)} » à la place, mêmes dates",
                                                segments=[{"codes": [v], "n": crit["segments"][0]["n"]}]):
                    return
            if seg_codes != [M.MEILLEUR]:
                essai("le meilleur pari de chaque match, mêmes dates",
                      segments=[{"codes": [M.MEILLEUR], "n": crit["segments"][0]["n"]}])
    # 3. tous les championnats
    def ligues():
        if crit.get("ligues"):
            essai("même pari, mêmes dates, tous les championnats", ligues=[], ligues_exclues=[])
    # 4. moins de matchs (exactement la demande, mais plus court)
    def moins():
        k = len(res["choix"])
        k = min(crit["n_demande"] - 1, len(res["pool"]) + sum(1 for c in res["choix"] if c.get("impose")))
        if 0 < k and not res.get("raisons") and len(crit["segments"]) == 1:
            nb_imp = sum(1 for c in res["choix"] if c.get("impose"))
            for k2 in range(k, 0, -1):
                if essai(f"exactement ta demande mais avec {k2} match{'s' if k2 > 1 else ''}",
                         segments=[{"codes": seg_codes, "n": k2}], n_force=k2, _plancher=0.30):
                    return
    # 5. cote visée impossible : changer le nombre de matchs
    def cote():
        if res.get("cote_ok") is False and len(crit["segments"]) == 1:
            n = crit["segments"][0]["n"]
            pc = res.get("cote_possible")
            trop_haute = not pc or (crit.get("cote_min") and pc[1] < crit["cote_min"])
            for n2 in ([n + 1, n + 2, n + 3] if trop_haute else [n - 1, n - 2]):
                if 1 <= n2 <= MAX_MATCHS and essai(f"la même cote visée avec {n2} matchs",
                                                   segments=[{"codes": seg_codes, "n": n2}]):
                    return
            if trop_haute and seg_codes != [M.MEILLEUR]:
                essai("la même cote visée avec le meilleur pari de chaque match (plus de choix)",
                      segments=[{"codes": [M.MEILLEUR], "n": n}])

    ordre = [cote, voisin, elargir, ligues, moins] if date_dite else [cote, elargir, voisin, ligues, moins]
    for f in ordre:
        f()
        if len(alts) >= 3:
            break
    return [(lib, c2, r2) for lib, c2, r2, _ in alts[:3]]


# ----------------------------------------------------------------------------- mise en forme

STRATS = {"securite": "plutôt sûr", "equilibre": "équilibré", "valeur": "value (cotes mal évaluées)"}


def _resume_demande(crit, maintenant):
    morceaux = []
    for s in crit["segments"]:
        morceaux.append(f"{s['n']} match{'s' if s['n'] > 1 else ''} « {_noms_paris(s['codes'])} »")
    txt = " + ".join(morceaux)
    for e in crit.get("equipes", []):
        txt += (" · dont " if e.get("dans_total", True) else " + ") + e["equipe"] + \
            {"win": " qui gagne", "dc": " qui ne perd pas"}.get(e["pari"], "")
    if crit.get("periode"):
        txt += f" · {crit['periode']}"
    else:
        txt += " · les 3 prochains jours (tu n'as pas donné de date)"
    if crit.get("ligues"):
        txt += " · " + ", ".join(ap.CHAMPIONNATS[c].split(" - ")[1] for c in crit["ligues"] if c in ap.CHAMPIONNATS)
    if crit.get("ligues_exclues"):
        txt += " · sans " + ", ".join(ap.CHAMPIONNATS[c].split(" - ")[1] for c in crit["ligues_exclues"] if c in ap.CHAMPIONNATS)
    if crit.get("exclure"):
        txt += " · sans " + ", ".join(crit["exclure"][:6]) + ("..." if len(crit["exclure"]) > 6 else "")
    if crit.get("cote_min") and crit.get("cote_max"):
        txt += (f" · cote totale autour de {crit['cote_vise']:g}" if crit.get("cote_vise")
                else f" · cote totale entre {crit['cote_min']:g} et {crit['cote_max']:g}")
    elif crit.get("cote_min"):
        txt += f" · cote totale d'au moins {crit['cote_min']:g}"
    elif crit.get("cote_max"):
        txt += f" · cote totale de {crit['cote_max']:g} maximum"
    if crit.get("cote_match_min"):
        txt += f" · cote d'au moins {crit['cote_match_min']:g} par match"
    if crit.get("p_min"):
        txt += f" · au moins {crit['p_min']:.0%} de chance par match"
    if "strategie" in crit["vu"]:
        txt += f" · {STRATS[crit['strategie']]}"
    if crit.get("mise"):
        txt += f" · mise {crit['mise']:,} F".replace(",", " ")
    return txt


def _ligne(i, c):
    m = c["match"]
    ko = _ko(m)
    est = "" if c["reelle"] else " (cote estimée)"
    drapeaux = ""
    if c.get("faible"):
        drapeaux += " ⚠️ moins sûr"
    if c.get("hors_periode"):
        drapeaux += " (hors de ta période)"
    return (f"{i}. **{m['dom']} - {m['ext']}** ({ap.CHAMPIONNATS[m['div']].split(' - ')[1]}, {ko:%d/%m} à {ko:%H:%M}) : "
            f"{M.MARCHES[c['code']]['nom']}, chance {c['p']:.0%}, cote {c['cote']:.2f}{est}{drapeaux}")


def _bloc_combine(res, crit):
    lignes = [_ligne(i, c) for i, c in enumerate(sorted(res["choix"], key=lambda c: _ko(c["match"])), 1)]
    if res["choix"]:
        t = f"Cote totale **{res['cote_totale']:.2f}**, chance que tout passe **{res['proba_totale']:.0%}**."
        if crit.get("mise"):
            mise, gain = f"{crit['mise']:,}".replace(",", " "), f"{crit['mise'] * res['cote_totale']:,.0f}".replace(",", " ")
            t += f" Pour {mise} F misés, gain possible {gain} F."
        lignes += ["", t]
        n_faibles = sum(1 for c in res["choix"] if c.get("faible"))
        if n_faibles:
            seuil = min(c.get("seuil", 0.6) for c in res["choix"] if c.get("faible"))
            lignes.append(f"⚠️ {n_faibles} sélection{'s' if n_faibles > 1 else ''} sous {seuil:.0%} de chance : "
                          "je les ai gardées pour respecter ta demande, mais elles fragilisent le ticket.")
    return lignes


def _pourquoi(crit, res, maintenant):
    """Explique en une ou deux phrases pourquoi la demande exacte n'est pas possible."""
    out = list(res["raisons"])
    if crit.get("debut") and crit["debut"].date() > (maintenant + timedelta(days=HORIZON_JOURS)).date():
        out.append(f"je n'analyse que les matchs des {HORIZON_JOURS} prochains jours")
    for seg, n, pris, nb_cands in res["manque_seg"]:
        ou = crit.get("periode") or "les 3 prochains jours"
        if crit.get("ligues"):
            ou += " en " + ", ".join(ap.CHAMPIONNATS[c].split(" - ")[1] for c in crit["ligues"] if c in ap.CHAMPIONNATS)
        if not res["pool"]:
            out.append(f"il n'y a aucun match à venir {('pour ' + ou) if crit.get('periode') else 'sur ' + ou} "
                       "parmi les championnats que je suis")
        elif len(res["pool"]) < crit["n_demande"]:
            k = len(res["pool"])
            t = f"il n'y a que {k} matchs à venir pour {ou}" if k > 1 else f"il n'y a qu'un seul match à venir pour {ou}"
            if pris < k:
                t += f", dont {pris} avec au moins {(crit.get('p_min') or 0.45):.0%} de chance pour « {_noms_paris(seg['codes'])} »"
            out.append(t)
        else:
            out.append(f"sur les {len(res['pool'])} matchs prévus ({ou}), seulement {pris} "
                       f"{'a' if pris <= 1 else 'ont'} au moins {(crit.get('p_min') or 0.45):.0%} de chance pour "
                       f"« {_noms_paris(seg['codes'])} » (il en faut {n})")
    if res.get("cote_ok") is False:
        pc = res.get("cote_possible")
        if pc:
            out.append(f"avec ces matchs, la cote totale possible va de {pc[0]:.2f} à {pc[1]:.2f} seulement")
        else:
            out.append("aucune combinaison de matchs n'atteint cette cote")
    return out


def _texte_reponse(crit, res, alts, maintenant):
    lignes = [f"**Ta demande** : {_resume_demande(crit, maintenant)}", ""]
    if res["complet"]:
        lignes.append("✅ C'est possible. Voici le combiné qui respecte exactement ta demande :")
        lignes.append("")
        lignes += _bloc_combine(res, crit)
        return lignes
    raisons = _pourquoi(crit, res, maintenant)
    lignes.append("❌ **Pas possible exactement** : " + " ; ".join(raisons) + ".")
    lignes.append("")
    if alts:
        lib, c2, r2 = alts[0]
        lignes.append(f"**Ma meilleure proposition** ({lib}) :")
        lignes.append("")
        lignes += _bloc_combine(r2, c2)
        if len(alts) > 1:
            lignes += ["", "**Autres possibilités** :"]
            for i, (lib, c2, r2) in enumerate(alts[1:], 2):
                lignes.append(f"- **Option {i}** : {lib}, {len(r2['choix'])} matchs, cote {r2['cote_totale']:.2f}, "
                              f"chance {r2['proba_totale']:.0%}")
            lignes.append("Écris « option 2 » (ou 3) pour voir le détail.")
    elif res["choix"]:
        lignes.append("Voici ce qui s'en approche le plus avec tes critères :")
        lignes.append("")
        lignes += _bloc_combine(res, crit)
    else:
        lignes.append("Je n'ai pas trouvé de variante proche qui marche. Essaie un autre jour ou un autre type de pari.")
    return lignes


# ----------------------------------------------------------------------------- autres réponses

def _fiche(ctx, eqs, crit):
    lignes = []
    vus = set()
    for e in eqs:
        m = _match_de(ctx, e["equipe"])
        if not m:
            lignes.append(f"Je ne trouve aucun match à venir de **{e['equipe']}** dans les {HORIZON_JOURS} prochains jours "
                          "parmi les championnats que je suis.")
            continue
        if id(m) in vus:
            continue
        vus.add(id(m))
        ko = _ko(m)
        lignes += [f"**{m['dom']} - {m['ext']}** ({ap.CHAMPIONNATS[m['div']]}, {ko:%d/%m} à {ko:%H:%M} GMT)",
                   f"Buts attendus {m['buts_attendus']:.1f}, score le plus probable {m['scores'][0][1]}. "
                   f"Victoire {m['dom']} {m['p']['1']:.0%}, nul {m['p']['X']:.0%}, victoire {m['ext']} {m['p']['2']:.0%}.", ""]
        if "pari" in crit["vu"]:
            for c in crit["segments"][0]["codes"]:
                codes = [x for x in M.MARCHES] if c == M.MEILLEUR else [c]
                for x in codes[:1] if c != M.MEILLEUR else []:
                    cote, reelle = m["cotes"][x]
                    lignes.append(f"- {M.MARCHES[x]['nom']} : chance {m['p'][x]:.0%}, cote {cote:.2f}"
                                  + ("" if reelle else " (estimée)"))
        if e["pari"] in ("win", "dc"):
            x = ("1" if m["dom"] == e["equipe"] else "2") if e["pari"] == "win" else ("1X" if m["dom"] == e["equipe"] else "X2")
            cote, reelle = m["cotes"][x]
            lignes.append(f"- {M.MARCHES[x]['nom']} ({e['equipe']}) : chance {m['p'][x]:.0%}, cote {cote:.2f}"
                          + ("" if reelle else " (estimée)"))
        opts = sorted(M.options_match(m, M.MEILLEUR, 1.2, False, ctx["critique"].get("fiabilite")),
                      key=lambda o: o["p"] * min(o["cote"], 2.0), reverse=True)[:5]
        lignes.append("Mes meilleurs paris sur ce match :")
        for o in opts:
            lignes.append(f"- {M.MARCHES[o['code']]['nom']} : chance {o['p']:.0%}, cote {o['cote']:.2f}"
                          + ("" if o["reelle"] else " (estimée)"))
        lignes.append("")
    lignes.append("Pour l'ajouter à un combiné, écris par exemple « 4 matchs dont " + eqs[0]["equipe"] + " gagne ».")
    return "\n".join(lignes)


def _liste(ctx, crit, maintenant):
    ms = _pool(ctx, crit, maintenant)
    ou = crit.get("periode") or "les 3 prochains jours"
    if not ms:
        return f"Aucun match à venir pour {ou} parmi les championnats que je suis."
    lignes = [f"**{len(ms)} match{'s' if len(ms) > 1 else ''}** pour {ou} :", ""]
    for m in ms[:30]:
        ko = _ko(m)
        lignes.append(f"- {ko:%d/%m %H:%M} **{m['dom']} - {m['ext']}** ({ap.CHAMPIONNATS[m['div']].split(' - ')[1]}) : "
                      f"{m['buts_attendus']:.1f} buts attendus, plus de 2,5 buts {m['p']['O25']:.0%}, "
                      f"les deux marquent {m['p']['BTTS']:.0%}")
    if len(ms) > 30:
        lignes.append(f"... et {len(ms) - 30} autres.")
    return "\n".join(lignes)


AIDE = ("Dis-moi exactement ce que tu veux, je respecte chaque critère ou je te dis pourquoi c'est impossible. Exemples :\n"
        "- « 5 matchs plus de 2,5 buts demain après 18h »\n"
        "- « 3 matchs les deux équipes marquent en Premier League ce week-end »\n"
        "- « combiné de 4 matchs cote 10 samedi »\n"
        "- « 2 matchs over 1,5 et 2 matchs double chance aujourd'hui »\n"
        "- « 4 matchs dont le PSG gagne, mise 2000 F »\n"
        "- « pronostic Arsenal », « quels matchs ce soir ? », « qu'as-tu appris de tes erreurs ? »")


def repondre_local(question, ctx, dernier=None, maintenant=None):
    """Renvoie (texte, critères retenus pour la suite de la conversation)."""
    maintenant = maintenant or datetime.utcnow()
    q = _norm(question).strip()
    if re.fullmatch(r"(bonjour|salut|bonsoir|hello|coucou|yo|cc|slt|bjr|hey)\W*( \w+)?\W*", q) or \
            re.search(r"^(aide|help|\?|que sais-tu faire|tu sais faire quoi|comment (ca marche|t'utiliser))", q):
        return "Bonjour ! " + AIDE, dernier
    mm = re.fullmatch(r"\W*(l'|la |le )?(option|proposition|choix|alternative)? ?(n°|numero )?(\d)\W*", q)
    if mm and (mm.group(2) or len(q) <= 3) and not (dernier and dernier.get("options")):
        return "Je n'ai pas d'autre option en attente. Fais-moi une demande et, si elle n'est pas possible, je te proposerai des options.", dernier
    if mm and dernier and dernier.get("options") and (mm.group(2) or len(q) <= 3):
        i = int(mm.group(4))
        if 1 <= i <= len(dernier["options"]):
            c2 = dict(dernier["options"][i - 1])
            res = _resoudre(ctx, c2, maintenant)
            lignes = [f"**Option {i}** : {_resume_demande(c2, maintenant)}", ""] + _bloc_combine(res, c2)
            c2["derniers_matchs"] = [c["match"]["dom"] for c in res["choix"]] + [c["match"]["ext"] for c in res["choix"]]
            c2["options"] = dernier["options"]
            return "\n".join(lignes), c2
        return f"Il n'y a que {len(dernier['options'])} option(s) pour ta dernière demande.", dernier
    if re.search(r"autocritique|as-tu appris|t'es trompe|tes erreurs|point faible|taux de reussite|es-tu fiable|tu es fiable", q):
        C = ctx["critique"]
        return "Voici ce que j'ai appris en revérifiant mes pronostics :\n\n" + "\n".join(f"- {l}" for l in C["lecons"]), dernier
    if re.search(r"types? de paris|quels paris (sais|peux|connais|proposes)|liste des paris", q):
        return "Je sais pronostiquer : " + ", ".join(m["nom"] for m in M.MARCHES.values()) + \
               ". Tu peux aussi demander « le meilleur pari de chaque match ».", dernier

    crit = comprendre(question, ctx, dernier, maintenant)
    vu = crit["vu"]
    if re.search(r"quels? matchs|liste (des|de) matchs|programme|calendrier|combien de matchs|matchs (au )?programme|qui joue", q) \
            and "nombre" not in vu:
        return _liste(ctx, crit, maintenant), dernier
    eqs = [e for e in crit.get("equipes", [])]
    if eqs and "nombre" not in vu and not re.search(r"combine|ticket|coupon|multiple", q):
        eqs_full = [{"equipe": e["equipe"], "pari": e["pari"]} for e in eqs]
        return _fiche(ctx, eqs_full, crit), dernier
    demande_combine = re.search(r"combine|ticket|coupon|pari|prono|propos|donne|conseil|cote|jouer|mise|selection|match", q)
    if not (vu - {"strategie"}) and not demande_combine:
        return "Je n'ai pas bien compris ta demande. " + AIDE, dernier
    if crit["n_demande"] > MAX_MATCHS:
        n0 = crit["n_demande"]
        crit["segments"] = [{"codes": crit["segments"][0]["codes"], "n": MAX_MATCHS}] if len(crit["segments"]) == 1 else crit["segments"]
        crit["n_demande"] = sum(s["n"] for s in crit["segments"])
        avert = (f"Un combiné de {n0} matchs n'a quasiment aucune chance de passer : je limite à {MAX_MATCHS} matchs.\n\n")
    else:
        avert = ""

    res = _resoudre(ctx, crit, maintenant)
    alts = [] if res["complet"] else _alternatives(ctx, crit, res, maintenant)
    lignes = _texte_reponse(crit, res, alts, maintenant)
    if res["complet"] and len(crit["segments"]) == 1 and sum(1 for c in res["choix"] if c.get("faible")) * 2 >= len(res["choix"]):
        # demande respectée mais fragile : on signale la variante plus sûre la plus proche
        for v in VOISINS.get(crit["segments"][0]["codes"][0], [])[:1]:
            c2 = {**crit, "segments": [{"codes": [v], "n": crit["segments"][0]["n"]}]}
            r2 = _resoudre(ctx, c2, maintenant)
            if r2["complet"] and r2["proba_totale"] > res["proba_totale"] * 1.3:
                alts = [("variante plus sûre", c2, r2)]
                lignes += ["", f"Variante plus sûre : « {_nom_pari(v)} » sur {len(r2['choix'])} matchs, cote "
                           f"{r2['cote_totale']:.2f}, chance {r2['proba_totale']:.0%}. Écris « option 1 » pour la voir."]
    seg_codes = crit["segments"][0]["codes"]
    fiab = ctx["critique"].get("fiabilite") or {}
    if len(seg_codes) == 1 and fiab.get(seg_codes[0]) is not None and fiab[seg_codes[0]] < 0:
        lignes.append("Attention : d'après mon autocritique, ce type de pari est un de mes points faibles en ce moment.")
    if res["choix"] and res["proba_totale"] and res["proba_totale"] < 0.15 and res["complet"]:
        lignes.append("Rappel : plus il y a de matchs, plus le combiné est fragile. Ne mise que ce que tu peux perdre.")
    lignes += ["", "Tu peux préciser : un autre jour, une heure, un championnat, une cote visée, ou « les mêmes paris mais d'autres matchs »."]
    final = res if res["complet"] or not alts else alts[0][2]
    crit["derniers_matchs"] = [c["match"]["dom"] for c in final["choix"]] + [c["match"]["ext"] for c in final["choix"]]
    crit["options"] = [c2 for _, c2, _ in alts]
    for c2 in crit["options"]:
        c2.pop("options", None)
    crit.pop("vu_txt", None)
    return avert + "\n".join(lignes), crit
