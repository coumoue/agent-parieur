"""Affichage des matchs par jour (pages En direct et Calendrier) et fiche détaillée d'un match."""
import importlib
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import streamlit as st

import direct as D
from services import esc

D = importlib.reload(D)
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
    lien = f"?match={esc(m['slug'])}~{esc(m['id'])}&jour={jour.isoformat()}"
    return (f"<a class='dz' href='{lien}' target='_self'><div class='t {cls}'>{t}</div>"
            f"<div class='eqs'>{nom('dom')}{nom('ext')}</div><div class='sc {cls}'>{sc}</div></a>")


def liste(jour, cle, vivant):
    """Filtres + liste des matchs du jour groupés par compétition (s'actualise toute seule si `vivant`)."""
    def _afficher():
        with st.spinner("Chargement des matchs de toutes les compétitions..."):
            ms = charger(jour)
        if not ms:
            if D.ETAT["erreurs"] and len(D.ETAT["erreurs"]) >= len(D.COMPETITIONS) // 2:
                st.warning("Le service des scores ne répond pas pour le moment. Réessaie dans quelques minutes.")
            else:
                st.info(f"Aucun match trouvé le {jour:%d/%m/%Y} dans les compétitions suivies.")
            return
        n_live = sum(m["etat"] == "in" for m in ms)
        n_fin = sum(m["etat"] == "post" for m in ms)
        n_av = sum(m["etat"] == "pre" for m in ms)
        opts = {"Tous": None, "En direct": "in", "Terminés": "post", "À venir": "pre"}
        c1, c2 = st.columns([3, 2], vertical_alignment="bottom")
        f = c1.segmented_control("Filtre", list(opts), default="Tous", label_visibility="collapsed",
                                 key=f"{cle}_f") or "Tous"
        q = c2.text_input("Rechercher", placeholder="Équipe ou compétition", label_visibility="collapsed",
                          key=f"{cle}_q")
        vus = [m for m in ms if (opts[f] is None or m["etat"] == opts[f])
               and (not q or q.lower() in (m["dom"] + " " + m["ext"] + " " + D.nom_competition(m["slug"])).lower())]
        maj = datetime.now(TZ)
        st.markdown(f"<div class='dz-tete'><span><b>{jour_long(jour)}</b> · {len(ms)} matchs · {n_fin} terminés · "
                    f"{n_av} à venir</span>"
                    + (f"<span class='dz-live'><span class='dz-point'></span>{n_live} en cours</span>" if n_live else "")
                    + f"<span>Mis à jour à {maj:%H:%M:%S}{' · actualisation auto' if vivant else ''}</span></div>",
                    unsafe_allow_html=True)
        st.caption("Touche un match pour voir sa fiche : statistiques, buts, compositions, forme des équipes.")
        if not vus:
            st.caption("Aucun match pour ce filtre.")
        for i, slug in enumerate(dict.fromkeys(m["slug"] for m in vus)):
            lot = [m for m in vus if m["slug"] == slug]
            live = sum(m["etat"] == "in" for m in lot)
            ouvert = " open" if (i < 25 or live or q or opts[f]) else ""
            st.markdown(f"<details class='dz-grp'{ouvert}><summary>{esc(D.nom_competition(slug))}<span>"
                        + (f"<span class='dz-live'>{live} en direct</span> · " if live else "")
                        + f"{len(lot)} match(s) ▾</span></summary>" + "".join(_ligne(m, jour) for m in lot)
                        + "</details>", unsafe_allow_html=True)

    if vivant:
        st.fragment(run_every=30)(_afficher)()
    else:
        _afficher()


# ----------------------------------------------------------------------------- fiche d'un match

def lire_lien():
    """Lit le match demandé dans l'adresse (?match=...&jour=...) puis nettoie l'adresse."""
    qp = st.query_params
    demande = None
    if "match" in qp:
        try:
            slug, eid = qp["match"].split("~", 1)
            jour = datetime.fromisoformat(qp.get("jour", "")).date()
            demande = (slug, eid, jour)
        except (ValueError, TypeError):
            pass
    for k in ("match", "jour"):
        if k in qp:
            del qp[k]
    return demande


def ouvrir_fiche(demande):
    slug, eid, jour = demande
    m = next((x for x in charger(jour) if x["id"] == eid and x["slug"] == slug), None)
    if m:
        _fiche(m)


@st.dialog("Fiche du match", width="large")
def _fiche(m):
    f = D.fiche(m["slug"], m["id"], m["etat"] == "in") or {}
    etat = "in" if m["etat"] == "in" else ""
    logo = lambda c: f"<img src='{esc(m['logo_' + c])}' alt=''>" if m["logo_" + c] else ""  # noqa: E731
    score = "–" if m["bd"] is None else f"{m['bd']} - {m['be']}"
    if m["tab"]:
        score += f"<small>t.a.b. {m['tab'][0]} - {m['tab'][1]}</small>"
    st.caption(f"{D.nom_competition(m['slug'])} · {jour_long(m['local'])} à {m['local']:%H:%M} (heure d'Abidjan)")
    st.markdown(f"<div class='fm-tete'><div>{logo('dom')}<div class='n'>{esc(m['dom'])}</div></div>"
                f"<div class='fm-score {etat}'>{score}<small>{esc(D.minute(m))}</small></div>"
                f"<div>{logo('ext')}<div class='n'>{esc(m['ext'])}</div></div></div>", unsafe_allow_html=True)
    t_res, t_stat, t_comp, t_forme, t_tv = st.tabs(["Résumé", "Statistiques", "Compositions", "Forme", "Où regarder"])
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
