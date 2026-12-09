"""Page En direct : le programme de tous les matchs du jour, toutes compétitions, avec les scores en direct."""
import importlib
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import streamlit as st

import direct as D
import theme
from services import esc

D = importlib.reload(D)
FUSEAU = "Africa/Abidjan"
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


@st.cache_data(ttl=30, show_spinner=False)
def _programme_vivant(jour_iso):
    return D.matchs_du_jour(datetime.fromisoformat(jour_iso).date(), FUSEAU)


@st.cache_data(ttl=20 * 60, show_spinner=False)
def _programme_stable(jour_iso):
    return D.matchs_du_jour(datetime.fromisoformat(jour_iso).date(), FUSEAU)


st.markdown("""<style>
.dz-tete{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;font-size:.8rem;color:var(--doux);margin:4px 0}
.dz-live{color:#FF5A5F;font-weight:800}
.dz-point{display:inline-block;width:8px;height:8px;border-radius:50%;background:#FF5A5F;margin-right:6px;animation:dzp 1.2s infinite}
@keyframes dzp{50%{opacity:.25}}
.dz-comp{display:flex;justify-content:space-between;align-items:center;margin:14px 0 4px;padding:6px 10px;background:var(--carte2);
  border-radius:10px;font-size:.78rem;font-weight:800;letter-spacing:.03em;text-transform:uppercase;color:var(--texte)}
.dz-comp span{font-weight:600;color:var(--doux);text-transform:none;letter-spacing:0}
details.dz{background:var(--carte);border:1px solid var(--bord);border-radius:12px;margin:4px 0}
details.dz summary{list-style:none;cursor:pointer;display:grid;grid-template-columns:54px 1fr 34px;gap:10px;align-items:center;padding:8px 10px}
details.dz summary::-webkit-details-marker{display:none}
details.dz[open]{border-color:#2E5A4C}
.dz .t{text-align:center;font-size:.8rem;font-weight:700;color:var(--doux)}
.dz .t.in{color:#FF5A5F}.dz .t.fin{color:var(--doux);font-weight:600}.dz .t.an{color:var(--or);font-size:.7rem}
.dz .eqs div{display:flex;align-items:center;gap:7px;font-size:.92rem;color:var(--texte);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;line-height:1.55}
.dz .eqs img{width:18px;height:18px;object-fit:contain;flex:none}
.dz .eqs .g{font-weight:800}
.dz .sc{text-align:right;font-weight:800;font-size:.95rem;line-height:1.55;color:var(--texte)}
.dz .sc.in{color:#FF5A5F}
.dz .plus{padding:2px 14px 12px 74px;font-size:.82rem;color:var(--doux)}
.dz .plus b{color:var(--texte)}
.dz .ev{display:flex;gap:8px;margin:2px 0}.dz .ev.ext{justify-content:flex-end;text-align:right}
.dz .tv{margin-top:8px;padding-top:8px;border-top:1px solid var(--bord)}
@media(max-width:600px){details.dz summary{grid-template-columns:46px 1fr 30px;gap:8px}.dz .plus{padding-left:14px}}
</style>""", unsafe_allow_html=True)

st.title("En direct")
tz = ZoneInfo(FUSEAU)
auj = datetime.now(tz).date()
a, b = st.columns([3, 2], vertical_alignment="bottom")
choix = a.segmented_control("Jour", ["Hier", "Aujourd'hui", "Demain"], default="Aujourd'hui",
                            label_visibility="collapsed", key="dz_jour") or "Aujourd'hui"
autre = b.date_input("Autre date", value=None, format="DD/MM/YYYY", label_visibility="collapsed", key="dz_date")
jour = autre or auj + timedelta(days={"Hier": -1, "Aujourd'hui": 0, "Demain": 1}[choix])
vivant = auj - timedelta(days=1) <= jour <= auj


def _ligne(m):
    etat = m["etat"]
    cls = {"in": "in", "post": "fin", "annule": "an"}.get(etat, "")
    t = esc(D.minute(m))
    if etat == "in":
        t = f"<span class='dz-point'></span>{t}" if t != "MT" else t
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
    plus = []
    for e in m["evts"]:
        ico = "⚽" if e["type"] == "but" else "🟥"
        note = f" ({e['note']})" if e["note"] else ""
        plus.append(f"<div class='ev {e['cote']}'>{esc(e['min'])} {ico} {esc(e['joueur'])}{esc(note)}</div>")
    if m["lieu"]:
        plus.append(f"<div>🏟 {esc(m['lieu'])}</div>")
    plus.append(f"<div>Coup d'envoi : <b>{m['local']:%d/%m à %H:%M}</b> (heure d'Abidjan)</div>")
    if etat in ("pre", "in"):
        tv = D.diffuseurs(m["slug"])
        plus.append("<div class='tv'>📺 <b>Où regarder légalement</b> : "
                    + (" · ".join(esc(x) for x in tv) if tv else
                       "pas de diffuseur connu en Afrique francophone pour cette compétition")
                    + "</div>")
    return (f"<details class='dz'><summary><div class='t {cls}'>{t}</div>"
            f"<div class='eqs'>{nom('dom')}{nom('ext')}</div><div class='sc {cls}'>{sc}</div></summary>"
            f"<div class='plus'>{''.join(plus)}</div></details>")


def _afficher():
    iso = jour.isoformat()
    with st.spinner("Chargement des matchs..."):
        ms = (_programme_vivant if vivant else _programme_stable)(iso)
    if not ms:
        if D.ETAT["erreurs"] and len(D.ETAT["erreurs"]) >= len(D.COMPETITIONS):
            st.warning("Le service des scores ne répond pas pour le moment. Réessaie dans quelques minutes.")
        else:
            st.info(f"Aucun match trouvé le {jour:%d/%m/%Y} dans les compétitions suivies.")
        return
    n_live = sum(m["etat"] == "in" for m in ms)
    n_fin = sum(m["etat"] == "post" for m in ms)
    n_av = sum(m["etat"] == "pre" for m in ms)
    opts = {"Tous": None, "En direct": "in", "Terminés": "post", "À venir": "pre"}
    c1, c2 = st.columns([3, 2], vertical_alignment="bottom")
    f = c1.segmented_control("Filtre", list(opts), default="Tous", label_visibility="collapsed", key="dz_f") or "Tous"
    q = c2.text_input("Rechercher", placeholder="Équipe ou compétition", label_visibility="collapsed", key="dz_q")
    vus = [m for m in ms if (opts[f] is None or m["etat"] == opts[f])
           and (not q or q.lower() in (m["dom"] + m["ext"] + D.COMPETITIONS[m["slug"]][0]).lower())]
    maj = datetime.now(tz)
    st.markdown(f"<div class='dz-tete'><span>{JOURS[jour.weekday()].capitalize()} {jour:%d/%m/%Y}</span>"
                + f"<span>{len(ms)} matchs · {n_fin} terminés · {n_av} à venir</span>"
                + (f"<span class='dz-live'><span class='dz-point'></span>{n_live} en cours</span>" if n_live else "")
                + (f"<span>Mis à jour à {maj:%H:%M:%S}{' · actualisation auto toutes les 30 s' if vivant else ''}</span>")
                + "</div>", unsafe_allow_html=True)
    if not vus:
        st.caption("Aucun match pour ce filtre.")
    for slug in dict.fromkeys(m["slug"] for m in vus):
        lot = [m for m in vus if m["slug"] == slug]
        live = sum(m["etat"] == "in" for m in lot)
        st.markdown(f"<div class='dz-comp'>{esc(D.COMPETITIONS[slug][0])}<span>"
                    + (f"<span class='dz-live'>{live} en direct</span> · " if live else "")
                    + f"{len(lot)} match(s)</span></div>" + "".join(_ligne(m) for m in lot),
                    unsafe_allow_html=True)


if vivant:
    st.fragment(run_every=30)(_afficher)()
else:
    _afficher()

with st.expander("📺 Regarder les matchs en direct"):
    st.markdown(
        "L'appli n'affiche pas de vidéo des matchs : les images appartiennent aux chaînes qui ont acheté les droits, "
        "et les sites de streaming gratuits non autorisés sont illégaux (et souvent pleins de pubs dangereuses). "
        "Pour chaque match à venir ou en cours, touche la ligne du match : l'appli t'indique **où le regarder "
        "légalement** en Afrique francophone.\n\n"
        f"- **Canal+ Afrique** ([site officiel]({D.SITE_CANAL})) : Premier League, Ligue 1, Bundesliga, LaLiga, "
        "la grande affiche de Ligue des champions du mercredi, compétitions CAF. Sur décodeur ou dans l'appli myCANAL.\n"
        "- **New World TV** : Ligue des champions (autres matchs), Europa League, Conference League, Serie A, "
        "une partie de LaLiga et de la Bundesliga. Sur décodeur ou dans l'appli New World TV.\n"
        f"- Ligue des champions : [liste officielle des diffuseurs par pays (UEFA)]({D.LIENS_OFFICIELS['ldc'][1]}).\n\n"
        "Les droits TV changent souvent d'une saison à l'autre : vérifie le programme du diffuseur avant le match.")
theme.bandeau_18()
