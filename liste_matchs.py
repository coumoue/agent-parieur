"""Affichage des matchs par jour (pages En direct et Calendrier) et fiche détaillée d'un match."""
import importlib
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import streamlit as st

import direct as D
import heures as H
from services import esc

D = importlib.reload(D)
H = importlib.reload(H)
FUSEAU = "Africa/Abidjan"
TZ = ZoneInfo(FUSEAU)
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
        "novembre", "décembre"]
RES = {"W": ("V", "#2EE59D"), "D": ("N", "#8FA3B8"), "L": ("D", "#FF6B6B")}

CSS = """<style>
.dz-tete{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;font-size:.8rem;color:var(--doux);margin:4px 0}
.dz-live{color:#FF5A5F;font-weight:800}
.dz-point{display:inline-block;width:8px;height:8px;border-radius:50%;background:#FF5A5F;margin-right:6px;animation:dzp 1.2s infinite}
@keyframes dzp{50%{opacity:.25}}
details.dz-grp{margin:12px 0 4px}
details.dz-grp>summary{list-style:none;cursor:pointer;display:flex;justify-content:space-between;align-items:center;padding:7px 10px;
  background:var(--carte2);border-radius:10px;font-size:.78rem;font-weight:800;letter-spacing:.03em;text-transform:uppercase;color:var(--texte)}
details.dz-grp>summary::-webkit-details-marker{display:none}
details.dz-grp>summary span{font-weight:600;color:var(--doux);text-transform:none;letter-spacing:0}
a.dz{display:grid;grid-template-columns:54px 1fr 34px;gap:10px;align-items:center;padding:8px 10px;margin:4px 0;
  background:var(--carte);border:1px solid var(--bord);border-radius:12px;text-decoration:none!important;color:inherit!important}
a.dz:hover{border-color:#2E5A4C;background:#1A2736}
.dz .t{text-align:center;font-size:.8rem;font-weight:700;color:var(--doux)}
.dz .t.in{color:#FF5A5F}.dz .t.fin{color:var(--doux);font-weight:600}.dz .t.an{color:var(--or);font-size:.7rem}
.dz .eqs div{display:flex;align-items:center;gap:7px;font-size:.92rem;color:var(--texte);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;line-height:1.55}
.dz .eqs img{width:18px;height:18px;object-fit:contain;flex:none}
.dz .eqs .g{font-weight:800}
.dz .sc{text-align:right;font-weight:800;font-size:.95rem;line-height:1.55;color:var(--texte)}
.dz .sc.in{color:#FF5A5F}
@media(max-width:600px){a.dz{grid-template-columns:46px 1fr 30px;gap:8px}}
.fm-tete{display:grid;grid-template-columns:1fr auto 1fr;gap:10px;align-items:center;text-align:center;margin:4px 0 10px}
.fm-tete img{width:46px;height:46px;object-fit:contain;display:block;margin:0 auto 4px}
.fm-tete .n{font-weight:700;font-size:.95rem;color:var(--texte)}
.fm-score{font-size:2rem;font-weight:900;color:var(--texte);white-space:nowrap}
.fm-score small{display:block;font-size:.8rem;font-weight:700;color:var(--doux)}
.fm-score.in, .fm-score.in small{color:#FF5A5F}
.fm-ev{display:grid;grid-template-columns:1fr 46px 1fr;gap:8px;font-size:.86rem;padding:4px 0;border-bottom:1px solid var(--bord);color:var(--texte)}
.fm-ev .m{text-align:center;color:var(--doux);font-weight:700}.fm-ev .d{text-align:right}
.fm-st{margin:9px 0}.fm-st .l{display:flex;justify-content:space-between;font-size:.84rem;color:var(--texte);margin-bottom:3px}
.fm-st .l span{color:var(--doux)}.fm-st .b{display:flex;gap:4px;height:7px}
.fm-st .b div{border-radius:4px}
.fm-j{font-size:.85rem;color:var(--texte);padding:2px 0}.fm-j small{color:var(--doux)}
.fm-f{display:flex;align-items:center;gap:8px;font-size:.82rem;padding:3px 0;color:var(--texte)}
.fm-f i{font-style:normal;font-weight:800;font-size:.72rem;color:#0E1621;border-radius:5px;width:20px;height:20px;display:inline-grid;place-items:center;flex:none}
.fm-f small{color:var(--doux)}
a.fm-f{text-decoration:none!important;color:var(--texte)!important;border-bottom:1px solid var(--bord);padding:6px 2px}
a.fm-f:hover{background:#1A2736}
a.lien-eq{color:var(--texte)!important;text-decoration:none!important;border-bottom:1px dashed var(--doux)}
a.lien-eq:hover{color:var(--menthe)!important}
.cl{font-size:.82rem;margin:4px 0}
.cl-l{display:grid;grid-template-columns:26px minmax(0,1fr) 28px 24px 24px 24px 38px 32px;gap:4px;align-items:center;padding:5px 6px;
  border-bottom:1px solid var(--bord);color:var(--texte)}
.cl-l span{text-align:center}.cl-l b{text-align:center}
.cl-l .cl-n{text-align:left;display:flex;gap:6px;align-items:center;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cl-n img{width:16px;height:16px;object-fit:contain;flex:none}
.cl-t{color:var(--doux);font-size:.72rem;font-weight:700}
.cl-moi{background:rgba(46,229,157,.10)}
</style>"""


def jour_long(d):
    return f"{JOURS[d.weekday()].capitalize()} {d.day} {MOIS[d.month - 1]}"


def charger(jour):
    return D.matchs_du_jour(jour, FUSEAU)


def _ligne(m, jour):
    etat = m["etat"]
    cls = {"in": "in", "post": "fin", "annule": "an"}.get(etat, "")
    t = esc(D.minute(m))
    if etat == "in" and t != "MT":
        t = f"<span class='dz-point'></span>{t}"
    g = m.get("gagnant")
    nom = lambda c: (f"<div class='{'g' if g == c else ''}'>"  # noqa: E731
                     + (f"<img src='{esc(m['logo_' + c])}' alt=''>" if m["logo_" + c] else "")
                     + f"{esc(m[c])}</div>")
    if m["bd"] is None:
        sc = "<div>&nbsp;</div><div>&nbsp;</div>"
    else:
        tab = m["tab"] or (None, None)
        sc = (f"<div>{m['bd']}{f' <small>({tab[0]})</small>' if tab[0] is not None else ''}</div>"
              f"<div>{m['be']}{f' <small>({tab[1]})</small>' if tab[1] is not None else ''}</div>")
    go = f"m|{m['slug']}|{m['id']}|{jour.isoformat()}"
    return (f"<a class='dz' href='#' data-go='{esc(go)}'><div class='t {cls}'>{t}</div>"
            f"<div class='eqs'>{nom('dom')}{nom('ext')}</div><div class='sc {cls}'>{sc}</div></a>")


def liste(jour, cle, vivant):
    """Filtres + liste des matchs du jour groupés par compétition (s'actualise toute seule si `vivant`).
    Si le jour n'est pas encore en mémoire, les grandes compétitions s'affichent d'abord, les autres ensuite."""
    def _afficher():
        opts = {"Tous": None, "En direct": "in", "Terminés": "post", "À venir": "pre"}
        c1, c2 = st.columns([3, 2], vertical_alignment="bottom")
        f = c1.segmented_control("Filtre", list(opts), default="Tous", label_visibility="collapsed",
                                 key=f"{cle}_f") or "Tous"
        q = c2.text_input("Rechercher", placeholder="Équipe ou compétition", label_visibility="collapsed",
                          key=f"{cle}_q")
        haut = st.container()            # filtre par heure (rempli une fois les matchs chargés)
        zone = st.empty()
        s = st.session_state
        # avant chargement complet : filtre déjà choisi (état de la visite)
        ok = lambda h: H.garder(h, s.get(f"{cle}_h_plages") or [], set(s.get(f"{cle}_h_precises") or []))  # noqa: E731
        if not D.en_cache(jour, FUSEAU):
            with zone.container():
                with st.spinner("Chargement des grandes compétitions..."):
                    ms = D.matchs_du_jour(jour, FUSEAU, list(D.PRINCIPALES))
                _rendu(ms, opts[f], q, ok, partiel=True)
            with st.spinner("Chargement des autres compétitions..."):
                ms = charger(jour)
        else:
            ms = charger(jour)
        with haut:
            ok = H.filtre(f"{cle}_h", [f"{m['local']:%H:%M}" for m in ms])
        with zone.container():
            _rendu(ms, opts[f], q, ok)

    def _rendu(ms, etat, q, ok=lambda h: True, partiel=False):
        if not ms:
            if partiel:
                return
            if D.ETAT["erreurs"] and len(D.ETAT["erreurs"]) >= len(D.COMPETITIONS) // 2:
                st.warning("Le service des scores ne répond pas pour le moment. Réessaie dans quelques minutes.")
            else:
                st.info(f"Aucun match trouvé le {jour:%d/%m/%Y} dans les compétitions suivies.")
            return
        n_live = sum(m["etat"] == "in" for m in ms)
        n_fin = sum(m["etat"] == "post" for m in ms)
        n_av = sum(m["etat"] == "pre" for m in ms)
        vus = [m for m in ms if (etat is None or m["etat"] == etat) and ok(f"{m['local']:%H:%M}")
               and (not q or q.lower() in (m["dom"] + " " + m["ext"] + " " + D.nom_competition(m["slug"])).lower())]
        maj = datetime.now(TZ)
        st.markdown(f"<div class='dz-tete'><span><b>{jour_long(jour)}</b> · {len(ms)} matchs · {n_fin} terminés · "
                    f"{n_av} à venir</span>"
                    + (f"<span class='dz-live'><span class='dz-point'></span>{n_live} en cours</span>" if n_live else "")
                    + f"<span>Mis à jour à {maj:%H:%M:%S}{' · actualisation auto' if vivant else ''}</span></div>",
                    unsafe_allow_html=True)
        st.caption("Touche un match pour voir sa fiche : statistiques, buts, compositions, forme, face-à-face.")
        if not vus:
            st.caption("Aucun match pour ce filtre.")
        for i, slug in enumerate(dict.fromkeys(m["slug"] for m in vus)):
            lot = [m for m in vus if m["slug"] == slug]
            live = sum(m["etat"] == "in" for m in lot)
            ouvert = " open" if (i < 25 or live or q or etat) else ""
            st.markdown(f"<details class='dz-grp'{ouvert}><summary>{esc(D.nom_competition(slug))}<span>"
                        + (f"<span class='dz-live'>{live} en direct</span> · " if live else "")
                        + f"{len(lot)} match(s) ▾</span></summary>" + "".join(_ligne(m, jour) for m in lot)
                        + "</details>", unsafe_allow_html=True)

    if vivant:
        st.fragment(run_every=30)(_afficher)()
    else:
        _afficher()


# ----------------------------------------------------------------------------- fiche d'un match

_JS_CLICS = """
export default function(component) {
    window.__apGo = component.setTriggerValue;
    if (!window.__apGoPret) {
        window.__apGoPret = true;
        document.addEventListener('click', (e) => {
            const a = e.target.closest && e.target.closest('[data-go]');
            if (!a) return;
            e.preventDefault();
            e.stopPropagation();
            if (window.__apGo) window.__apGo('go', a.getAttribute('data-go'));
        }, true);
    }
}
"""
_clics = globals().get("_clics")
if _clics is None:
    try:
        _clics = st.components.v2.component("agent_parieur.clics", js=_JS_CLICS)
    except Exception:                           # Streamlit trop ancien
        _clics = None


def capter():
    """À appeler à chaque affichage (app.py) : renvoie l'élément touché (match ou équipe) ou None.
    Les clics sont captés dans la page, sans la recharger : la session et la connexion restent."""
    if _clics is None:
        return None
    try:
        r = _clics(key="ap_clics", on_go_change=lambda: None)
        return getattr(r, "go", None)
    except Exception:
        return None


def ouvrir(go):
    """Ouvre la fiche demandée : 'm|slug|id|jour' (match) ou 't|slug|id' (équipe)."""
    try:
        p = go.split("|")
        if p[0] == "m":
            m = trouver(p[1], p[2], datetime.fromisoformat(p[3]).date())
            if m:
                _fiche(m)
            else:
                st.toast("Détails de ce match indisponibles pour le moment.")
        elif p[0] == "t":
            _fiche_equipe(p[1], p[2])
        elif p[0] == "p":                       # match d'un pronostic : p|div|date|dom|ext
            slug = slug_espn(p[1])
            m = rapprocher(slug, datetime.fromisoformat(p[2]).date(), p[3], p[4]) if slug else None
            if m:
                _fiche(m)
            else:
                st.toast("Statistiques détaillées indisponibles pour ce match chez notre fournisseur de scores.")
        elif p[0] == "q":                       # équipe d'un pronostic : q|div|nom
            slug = slug_espn(p[1])
            tid = equipe_par_nom(slug, p[2]) if slug else None
            if tid:
                _fiche_equipe(slug, tid)
            else:
                st.toast("Fiche indisponible pour cette équipe chez notre fournisseur de scores.")
    except (ValueError, IndexError):
        return


# ----------------------------------------------------------------------------- pronostics -> fiches ESPN

# Championnats des pronostics (codes football-data.co.uk) -> compétitions ESPN
DIV_ESPN = {"E0": "eng.1", "E1": "eng.2", "E2": "eng.3", "E3": "eng.4", "EC": "eng.5", "SC0": "sco.1", "SC1": "sco.2",
            "D1": "ger.1", "D2": "ger.2", "I1": "ita.1", "I2": "ita.2", "SP1": "esp.1", "SP2": "esp.2", "F1": "fra.1",
            "F2": "fra.2", "N1": "ned.1", "B1": "bel.1", "P1": "por.1", "T1": "tur.1", "G1": "gre.1",
            "CL": "uefa.champions", "EL": "uefa.europa", "ECL": "uefa.europa.conf"}


def slug_espn(div):
    """Compétition ESPN d'un championnat des pronostics (les championnats venus d'ESPN ont déjà ce code)."""
    return DIV_ESPN.get(div) or (div if "." in str(div) else None)


# Noms courts de football-data.co.uk -> noms complets
ALIAS = {"man city": "manchester city", "man united": "manchester united", "nott'm forest": "nottingham forest",
         "wolves": "wolverhampton wanderers", "sheffield weds": "sheffield wednesday", "sheffield united": "sheffield united",
         "qpr": "queens park rangers", "west brom": "west bromwich albion", "ath madrid": "atletico madrid",
         "ath bilbao": "athletic club", "betis": "real betis", "sociedad": "real sociedad", "celta": "celta vigo",
         "espanol": "espanyol", "vallecano": "rayo vallecano", "m'gladbach": "borussia monchengladbach",
         "ein frankfurt": "eintracht frankfurt", "leverkusen": "bayer leverkusen", "fc koln": "koln",
         "paris sg": "paris saint-germain", "st etienne": "saint-etienne", "inter": "internazionale", "milan": "ac milan",
         "sp lisbon": "sporting cp", "for sittard": "fortuna sittard", "spal": "spal", "sp gijon": "sporting gijon",
         "la coruna": "deportivo la coruna", "st pauli": "st. pauli", "greuther furth": "greuther furth",
         "dortmund": "borussia dortmund", "bayern munich": "bayern munich", "hertha": "hertha berlin",
         "union berlin": "union berlin", "mainz": "mainz 05", "olympiakos": "olympiacos", "paok": "paok salonika",
         "ad. demirspor": "adana demirspor", "buyuksehyr": "istanbul basaksehir", "basaksehir": "istanbul basaksehir"}


def _norm(n):
    import unicodedata
    n = unicodedata.normalize("NFKD", str(n)).encode("ascii", "ignore").decode().lower()
    n = ALIAS.get(n, n)
    for c in ".-'&":
        n = n.replace(c, " ")
    mots = [w for w in n.split() if w not in {"fc", "afc", "cf", "sc", "ac", "cd", "sv", "ssc", "as", "club", "de", "the"}]
    return " ".join(mots)


def _sim(a, b):
    from difflib import SequenceMatcher
    a, b = _norm(a), _norm(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if a in b or b in a:
        return 0.9
    ta, tb = set(a.split()), set(b.split())
    commun = len(ta & tb) / max(1, min(len(ta), len(tb)))
    return max(SequenceMatcher(None, a, b).ratio(), 0.85 * commun)


def rapprocher(slug, jour, dom, ext):
    """Le match ESPN correspondant à un match des pronostics (mêmes équipes, même jour à 1 jour près)."""
    meilleur, score = None, 0.0
    for d in (jour, jour - timedelta(days=1), jour + timedelta(days=1)):
        for x in D._telecharger(slug, d):
            sd, se = _sim(dom, x["dom"]), _sim(ext, x["ext"])
            if min(sd, se) >= 0.5 and sd + se > score:
                meilleur, score = x, sd + se
        if score >= 1.6:
            break
    return dict(meilleur, local=meilleur["utc"].astimezone(TZ)) if meilleur and score >= 1.3 else None


def equipe_par_nom(slug, nom):
    """Identifiant ESPN d'une équipe à partir de son nom (via le classement de la compétition)."""
    meilleur, score = None, 0.0
    for _, lignes in D.classement(slug):
        for l in lignes:
            s_ = _sim(nom, l["nom"])
            if s_ > score:
                meilleur, score = l["id"], s_
    return meilleur if score >= 0.65 else None


def attr_match(m):
    """Attribut data-go d'un match des pronostics (dict avec div, date, dom, ext)."""
    return esc(f"p|{m['div']}|{m['date'].isoformat()}|{m['dom']}|{m['ext']}")


def attr_equipe(div, nom):
    return esc(f"q|{div}|{nom}")


def trouver(slug, eid, jour):
    """Retrouve un match par son identifiant (quelques requêtes seulement, en cache)."""
    for d in (jour, jour - timedelta(days=1), jour + timedelta(days=1)):
        for x in D._telecharger(slug, d):
            if x["id"] == eid:
                return dict(x, local=x["utc"].astimezone(TZ))
    return None


def _lien_eq(slug, tid, nom, cls=""):
    if not tid:
        return esc(nom)
    return f"<a href='#' class='lien-eq {cls}' data-go='{esc(f't|{slug}|{tid}')}'>{esc(nom)}</a>"


def _lien_m(m):
    j = m["utc"].astimezone(TZ).date().isoformat()
    return esc(f"m|{m['slug']}|{m['id']}|{j}")


def _ligne_mini(m, tid=None):
    """Ligne compacte d'un match (forme, confrontations, calendrier d'équipe), cliquable."""
    d = m["utc"].astimezone(TZ)
    if m["bd"] is None:
        sc = f"{d:%H:%M}"
        res = ""
    else:
        sc = f"{m['bd']} - {m['be']}"
        res = ""
        if tid:
            moi, lui = (m["bd"], m["be"]) if m["id_dom"] == str(tid) else (m["be"], m["bd"])
            r = "W" if moi > lui else ("D" if moi == lui else "L")
            res = f"<i style='background:{RES[r][1]}'>{RES[r][0]}</i>"
    return (f"<a href='#' class='fm-f lien' data-go='{_lien_m(m)}'>{res}<span><small>{d:%d/%m/%y} · {esc(m.get('comp', ''))}</small><br>"
            f"{esc(m['dom'])} <b>{sc}</b> {esc(m['ext'])}</span></a>")


@st.dialog("Fiche du match", width="large")
def _fiche(m):
    f = D.fiche(m["slug"], m["id"], m["etat"] == "in") or {}
    etat = "in" if m["etat"] == "in" else ""
    logo = lambda c: f"<img src='{esc(m['logo_' + c])}' alt=''>" if m["logo_" + c] else ""  # noqa: E731
    score = "–" if m["bd"] is None else f"{m['bd']} - {m['be']}"
    if m["tab"]:
        score += f"<small>t.a.b. {m['tab'][0]} - {m['tab'][1]}</small>"
    st.caption(f"{D.nom_competition(m['slug'])} · {jour_long(m['local'])} à {m['local']:%H:%M} (heure d'Abidjan)")
    st.markdown(f"<div class='fm-tete'><div>{logo('dom')}<div class='n'>{_lien_eq(m['slug'], m.get('id_dom'), m['dom'])}</div></div>"
                f"<div class='fm-score {etat}'>{score}<small>{esc(D.minute(m))}</small></div>"
                f"<div>{logo('ext')}<div class='n'>{_lien_eq(m['slug'], m.get('id_ext'), m['ext'])}</div></div></div>",
                unsafe_allow_html=True)
    st.caption("Touche le nom d'une équipe pour ouvrir sa fiche.")
    t_res, t_stat, t_comp, t_forme, t_h2h, t_cl, t_tv = st.tabs(
        ["Résumé", "Statistiques", "Compositions", "Forme", "Face-à-face", "Classement", "Où regarder"])
    with t_res:
        evts = f.get("evts") or [{"min": e["min"], "ico": "⚽" if e["type"] == "but" else "🟥",
                                  "txt": e["joueur"] + (f" ({e['note']})" if e["note"] else ""), "cote": e["cote"]}
                                 for e in m["evts"]]
        if evts:
            st.markdown("".join(
                f"<div class='fm-ev'><div class='d'>{(esc(e['txt']) + ' ' + e['ico']) if e['cote'] == 'dom' else ''}</div>"
                f"<div class='m'>{esc(e['min'])}</div><div>{(e['ico'] + ' ' + esc(e['txt'])) if e['cote'] == 'ext' else ''}</div></div>"
                for e in evts), unsafe_allow_html=True)
        else:
            st.caption("Pas encore de fait de match." if m["etat"] != "post" else "Faits de match non publiés pour ce match.")
        info = f.get("info") or {}
        lignes = []
        if info.get("stade") or m["lieu"]:
            lignes.append(f"🏟 {info.get('stade') or m['lieu']}{', ' + info['ville'] if info.get('ville') else ''}")
        if info.get("arbitre"):
            lignes.append(f"🧑‍⚖️ Arbitre : {info['arbitre']}")
        if info.get("spectateurs"):
            lignes.append(f"👥 {int(info['spectateurs']):,} spectateurs".replace(",", " "))
        if lignes:
            st.caption("  \n".join(lignes))
    with t_stat:
        if f.get("stats"):
            h = []
            for lib, d, e, pct in f["stats"]:
                tot = (d + e) or 1
                fmt = (lambda v: f"{v:.0f} %") if pct else (lambda v: f"{v:.0f}")
                h.append(f"<div class='fm-st'><div class='l'><b>{fmt(d)}</b><span>{lib}</span><b>{fmt(e)}</b></div>"
                         f"<div class='b'><div style='flex:{d / tot:.3f};background:{'#2EE59D' if d >= e else '#2E5A4C'}'></div>"
                         f"<div style='flex:{e / tot:.3f};background:{'#FFC94D' if e >= d else '#5C4D2A'}'></div></div></div>")
            st.markdown("".join(h), unsafe_allow_html=True)
        else:
            st.caption("Les statistiques apparaissent pendant le match." if m["etat"] == "pre"
                       else "Statistiques non publiées pour ce match.")
    with t_comp:
        comp = f.get("compos") or {}
        if comp.get("dom") or comp.get("ext"):
            cols = st.columns(2)
            for col, c in zip(cols, ("dom", "ext")):
                x = comp.get(c)
                with col:
                    st.markdown(f"**{m[c]}**" + (f" · {x['formation']}" if x and x["formation"] else ""))
                    if not x:
                        st.caption("Composition non publiée.")
                        continue
                    st.markdown("".join(f"<div class='fm-j'><small>{esc(n)}</small> {esc(nom)} <small>{esc(p)}</small></div>"
                                        for n, nom, p in x["titulaires"]), unsafe_allow_html=True)
                    if x["remplacants"]:
                        st.caption("Remplaçants")
                        st.markdown("".join(f"<div class='fm-j'><small>{esc(n)}</small> {esc(nom)}"
                                            f"{' 🔁' if nom in x['entres'] else ''}</div>"
                                            for n, nom, p in x["remplacants"]), unsafe_allow_html=True)
        else:
            st.caption("Les compositions sont publiées environ une heure avant le coup d'envoi.")
    with t_forme:
        forme = f.get("forme") or {}
        if forme:
            cols = st.columns(2)
            for col, c in zip(cols, ("dom", "ext")):
                with col:
                    st.markdown(f"**{m[c]}** · 5 derniers matchs")
                    st.markdown("".join(
                        f"<div class='fm-f'><i style='background:{RES.get(e['res'], ('?', '#5B6E84'))[1]}'>"
                        f"{RES.get(e['res'], ('?',))[0]}</i><span>{esc(e['lieu'])} {esc(e['adv'])} <b>{esc(e['score'])}</b>"
                        f"<br><small>{esc(e['date'])} · {esc(e['comp'])}</small></span></div>"
                        for e in forme.get(c, [])) or "<small>Non disponible</small>", unsafe_allow_html=True)
        else:
            st.caption("Forme des équipes non disponible pour ce match.")
    with t_h2h:
        if m.get("id_dom") and m.get("id_ext"):
            with st.spinner("Recherche des confrontations..."):
                h2h = D.confrontations(m["slug"], m["id_dom"], m["id_ext"])
            if h2h:
                v = {"dom": 0, "nul": 0, "ext": 0}
                for x in h2h:
                    a, b = (x["bd"], x["be"]) if x["id_dom"] == m["id_dom"] else (x["be"], x["bd"])
                    v["dom" if a > b else ("nul" if a == b else "ext")] += 1
                st.markdown(f"<div class='perf'><div><b>{v['dom']}</b>victoire(s) {esc(m['dom'])}</div><div><b>{v['nul']}</b>nul(s)</div>"
                            f"<div><b>{v['ext']}</b>victoire(s) {esc(m['ext'])}</div></div>", unsafe_allow_html=True)
                st.markdown("".join(_ligne_mini(x, m["id_dom"]) for x in h2h), unsafe_allow_html=True)
                st.caption(f"{len(h2h)} dernière(s) confrontation(s) dans cette compétition (5 dernières saisons). "
                           f"Résultat V/N/D vu du côté de {m['dom']}.")
            else:
                st.caption("Aucune confrontation récente trouvée entre ces deux équipes dans cette compétition.")
    with t_cl:
        _tableau(m["slug"], {m.get("id_dom"), m.get("id_ext")})
    with t_tv:
        tv = D.diffuseurs(m["slug"])
        if tv:
            st.markdown("Diffuseurs officiels en Afrique francophone :\n\n" + "\n".join(f"- {x}" for x in tv))
        else:
            st.markdown("Pas de diffuseur connu en Afrique francophone pour cette compétition.")
        st.caption("L'appli ne diffuse pas de vidéo : seules les chaînes détentrices des droits peuvent montrer les matchs. "
                   "Les droits changent souvent : vérifie le programme du diffuseur.")
    if m["etat"] == "in":
        st.button("Actualiser", icon=":material/refresh:", key="fm_maj")


def _tableau(slug, surligner=()):
    groupes = D.classement(slug)
    if not groupes:
        st.caption("Pas de classement pour cette compétition (coupe à élimination directe ou données indisponibles).")
        return
    for nom, lignes in groupes:
        if len(groupes) > 1 and nom:
            st.markdown(f"**{nom}**")
        h = ["<div class='cl'><div class='cl-l cl-t'><span>#</span><span>Équipe</span><span>MJ</span><span>V</span>"
             "<span>N</span><span>D</span><span>Diff</span><span>Pts</span></div>"]
        for l in lignes:
            fond = " cl-moi" if l["id"] in surligner else ""
            bord = f"border-left:3px solid {l['couleur']}" if l["couleur"].startswith("#") else "border-left:3px solid transparent"
            img = f"<img src='{esc(l['logo'])}' alt=''>" if l["logo"] else ""
            h.append(f"<div class='cl-l{fond}' style='{bord}' title='{esc(l['note'])}'><span>{l['rang'] or ''}</span>"
                     f"<span class='cl-n'>{img}{_lien_eq(slug, l['id'], l['nom'])}</span><span>{l['mj'] or 0}</span>"
                     f"<span>{l['v'] or 0}</span><span>{l['n'] or 0}</span><span>{l['d'] or 0}</span>"
                     f"<span>{(l['diff'] or 0):+d}</span><b>{l['pts'] or 0}</b></div>")
        st.markdown("".join(h) + "</div>", unsafe_allow_html=True)
    notes = {}
    for _, lignes in groupes:
        for l in lignes:
            if l["note"] and l["couleur"].startswith("#"):
                notes.setdefault(l["note"], l["couleur"])
    if notes:
        st.markdown("<div class='legende'>" + "".join(f"<span><i style='background:{c}'></i>{esc(n)}</span>"
                                                     for n, c in notes.items()) + "</div>", unsafe_allow_html=True)


@st.dialog("Fiche de l'équipe", width="large")
def _fiche_equipe(slug, tid):
    with st.spinner("Chargement de l'équipe..."):
        e = D.equipe(slug, tid)
    logo = f"<img src='{esc(e['logo'])}' alt='' style='width:56px;height:56px;object-fit:contain'>" if e["logo"] else ""
    st.markdown(f"<div style='display:flex;gap:14px;align-items:center;margin-bottom:6px'>{logo}<div>"
                f"<div style='font-size:1.3rem;font-weight:800;color:var(--texte)'>{esc(e['nom'] or 'Équipe')}</div>"
                f"<div style='color:var(--doux);font-size:.85rem'>{esc(D.nom_competition(e['ligue']))}"
                f"{' · ' + esc(traduire_rang(e['resume'])) if e['resume'] else ''}"
                f"{' · bilan ' + esc(e['bilan']) + ' (V-N-D)' if e['bilan'] else ''}</div></div></div>",
                unsafe_allow_html=True)
    t_res, t_prog, t_cl, t_eff = st.tabs(["Résultats", "Programme", "Classement", "Effectif"])
    with t_res:
        r = e["resultats"][:10]
        if r:
            forme = "".join(_res_badge(m, tid) for m in r[:5])
            st.markdown(f"<div class='fm-f'>Forme (5 derniers) : {forme}</div>", unsafe_allow_html=True)
            st.markdown("".join(_ligne_mini(m, tid) for m in r), unsafe_allow_html=True)
        else:
            st.caption("Pas de résultat disponible cette saison dans cette compétition.")
    with t_prog:
        p = e["programme"][:10]
        if p:
            st.markdown("".join(_ligne_mini(m) for m in p), unsafe_allow_html=True)
        else:
            st.caption("Pas de match à venir publié.")
    with t_cl:
        _tableau(e["ligue"], {str(tid)})
    with t_eff:
        joueurs = D.effectif(e["ligue"], tid)
        if joueurs:
            st.dataframe([{"N°": j["num"], "Joueur": j["nom"], "Poste": POSTES.get(j["poste"], j["poste"]),
                           "Âge": j["age"], "Nationalité": j["pays"]} for j in joueurs],
                         hide_index=True, width="stretch")
        else:
            st.caption("Effectif non disponible.")
    st.caption("Touche un match pour voir sa fiche, ou une équipe du classement pour ouvrir la sienne.")


POSTES = {"Goalkeeper": "Gardien", "Defender": "Défenseur", "Midfielder": "Milieu", "Forward": "Attaquant"}


def traduire_rang(t):
    """'1st in English Premier League' -> '1er en English Premier League'."""
    import re
    return re.sub(r"^(\d+)(st|nd|rd|th) in ", lambda x: f"{x.group(1)}{'er' if x.group(1) == '1' else 'e'} en ", t)


def _res_badge(m, tid):
    moi, lui = (m["bd"], m["be"]) if m["id_dom"] == str(tid) else (m["be"], m["bd"])
    r = "W" if moi > lui else ("D" if moi == lui else "L")
    return f"<i style='background:{RES[r][1]}'>{RES[r][0]}</i>"


def bloc_tv():
    with st.expander("📺 Regarder les matchs en direct"):
        st.markdown(
            "L'appli n'affiche pas de vidéo des matchs : les images appartiennent aux chaînes qui ont acheté les droits, "
            "et les sites de streaming gratuits non autorisés sont illégaux (et souvent pleins de pubs dangereuses). "
            "Dans la fiche de chaque match, l'onglet **Où regarder** indique la chaîne qui le diffuse légalement "
            "en Afrique francophone.\n\n"
            f"- **Canal+ Afrique** ([site officiel]({D.SITE_CANAL})) : Premier League, Ligue 1, Bundesliga, LaLiga, "
            "la grande affiche de Ligue des champions du mercredi, compétitions CAF. Sur décodeur ou dans l'appli myCANAL.\n"
            "- **New World TV** : Ligue des champions (autres matchs), Europa League, Conference League, Serie A, "
            "une partie de LaLiga et de la Bundesliga. Sur décodeur ou dans l'appli New World TV.\n"
            f"- Ligue des champions : [liste officielle des diffuseurs par pays (UEFA)]({D.LIENS_OFFICIELS['ldc'][1]}).\n\n"
            "Les droits TV changent souvent d'une saison à l'autre : vérifie le programme du diffuseur avant le match.")


def aujourdhui():
    return datetime.now(TZ).date()


def proche(jour):
    """Vrai si des matchs de ce jour peuvent être en cours (actualisation automatique)."""
    auj = aujourdhui()
    return auj - timedelta(days=1) <= jour <= auj
