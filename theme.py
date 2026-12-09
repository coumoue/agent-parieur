"""Styles communs à toutes les pages (thème sombre « nuit et menthe », design propre à l'appli)."""
import streamlit as st

# Couleurs de l'appli (réutilisées dans les graphiques)
FOND, CARTE, BORD = "#0E1621", "#17222F", "#24344A"
TEXTE, DOUX = "#E6EDF3", "#8FA3B8"
MENTHE, OR, ROUGE, GRIS = "#2EE59D", "#FFC94D", "#FF6B6B", "#5B6E84"


def niveau(p):
    """Code couleur de la confiance : vert (forte), or (moyenne), rouge (faible)."""
    p = round(p, 2)
    return "haut" if p >= 0.75 else ("moyen" if p >= 0.6 else "bas")


def risque(p):
    return {"haut": "Risque faible", "moyen": "Risque moyen", "bas": "Risque élevé"}[niveau(p)]


def appliquer():
    _css()


def _css():
    st.markdown("""
<style>
:root{--fond:#0E1621;--carte:#17222F;--carte2:#1D2A3A;--bord:#24344A;--texte:#E6EDF3;--doux:#8FA3B8;
  --menthe:#2EE59D;--or:#FFC94D;--rouge:#FF6B6B;--gris:#5B6E84}
.block-container{padding-top:1rem;max-width:860px}
.hero{background:linear-gradient(140deg,#14324A 0%,#123A35 60%,#0F4A38 100%);color:#fff;border:1px solid var(--bord);
  border-radius:20px;padding:18px 20px;margin-bottom:14px;position:relative;overflow:hidden}
.hero:after{content:"";position:absolute;right:-70px;top:-70px;width:230px;height:230px;border-radius:50%;
  background:radial-gradient(circle,rgba(46,229,157,.25),transparent 70%)}
.hero h1{color:#fff;font-size:1.7rem;margin:0 0 4px;padding:0;line-height:1.1}
.hero p{margin:0;color:var(--doux);font-size:.93rem}
.hero .kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:8px;margin-top:14px}
.hero .kpis div{background:rgba(255,255,255,.06);border-radius:12px;padding:8px 10px;font-size:.74rem;color:var(--doux)}
.hero .kpis b{display:block;font-size:1.15rem;color:#fff}
.carte{background:var(--carte);border:1px solid var(--bord);border-radius:16px;padding:14px 16px;margin:10px 0 4px}
.carte .haut{display:flex;justify-content:space-between;gap:10px;align-items:center;font-size:.8rem;color:var(--doux)}
.badge{background:rgba(46,229,157,.12);color:var(--menthe);border-radius:999px;padding:2px 10px;font-weight:600;white-space:nowrap}
.carte .corps{display:flex;align-items:center;gap:14px;margin-top:8px}
.anneau{flex:none;width:62px;height:62px;border-radius:50%;display:grid;place-items:center;
  background:conic-gradient(var(--c,#2EE59D) calc(var(--p)*1%),#2A3A50 0)}
.anneau span{width:50px;height:50px;border-radius:50%;background:var(--carte);display:grid;place-items:center;
  font-weight:800;font-size:.95rem;color:var(--texte)}
.equipes{flex:1;font-weight:700;font-size:1.02rem;line-height:1.4;color:var(--texte)}
.equipes .f{display:inline-flex;gap:3px;margin-left:6px;vertical-align:middle}
.f i{width:16px;height:16px;border-radius:4px;font-size:10px;font-style:normal;color:#0E1621;font-weight:800;display:inline-grid;place-items:center}
.f .V{background:#2EE59D}.f .N{background:#8FA3B8}.f .D{background:#FF6B6B}
.cote{flex:none;text-align:center;background:rgba(255,201,77,.12);color:var(--or);border:1px solid rgba(255,201,77,.35);border-radius:12px;padding:6px 12px}
.cote small{display:block;font-size:.65rem;opacity:.8}.cote b{font-size:1.15rem}
.details{display:flex;gap:16px;flex-wrap:wrap;margin-top:8px;font-size:.82rem;color:var(--doux)}
.details b{color:var(--texte)}
.ticket{background:linear-gradient(135deg,#1B2B3F,#163A33);border:1px solid #2E5A4C;color:#fff;border-radius:18px;padding:16px 18px;margin:8px 0}
.ticket .l{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}
.ticket small{color:var(--doux);display:block;font-size:.75rem}.ticket b{font-size:1.4rem}
.ticket .warn{font-size:.78rem;color:var(--doux);margin-top:8px}
.statut{border-radius:999px;padding:2px 10px;font-size:.78rem;font-weight:700}
.gagne{background:rgba(46,229,157,.15);color:var(--menthe)}.perdu{background:rgba(255,107,107,.15);color:var(--rouge)}
.attente{background:rgba(143,163,184,.15);color:var(--doux)}
.pari{display:inline-block;background:rgba(46,229,157,.12);color:var(--menthe);border-radius:8px;padding:3px 9px;font-weight:700;
  font-size:.85rem;margin-top:8px}
.est{font-size:.62rem;opacity:.75;display:block}
.bar3{display:flex;height:22px;border-radius:7px;overflow:hidden;font-size:.72rem;font-weight:700;color:#0E1621;margin:4px 0 10px}
.bar3 div{display:grid;place-items:center;min-width:0}
/* --- liste des matchs par championnat */
.ligue-tete{display:flex;justify-content:space-between;align-items:center;margin:16px 0 6px;padding:0 2px;
  font-size:.8rem;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:var(--doux)}
.ligue-tete span{background:var(--carte2);border-radius:999px;padding:1px 9px;font-size:.72rem;letter-spacing:0}
.lm{display:grid;grid-template-columns:52px minmax(90px,1fr) minmax(0,46%);gap:12px;align-items:center;background:var(--carte);
  border:1px solid var(--bord);border-left:4px solid var(--c,#2EE59D);border-radius:14px;padding:10px 12px;margin:6px 0 2px}
.lm .h{text-align:center;font-weight:800;font-size:.95rem;color:var(--texte)}.lm .h small{display:block;font-weight:500;font-size:.66rem;color:var(--doux)}
.lm .eq{font-weight:600;line-height:1.35;color:var(--texte);min-width:0}
.lm .eq div{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.lm .eq .sc{font-weight:800;color:var(--texte);float:right;margin-left:8px}
.lm .pr{text-align:right;min-width:0;font-size:.78rem;color:var(--doux)}
.lm .pr b{display:block;color:var(--texte);font-size:.86rem;margin-bottom:3px}
.conf{display:inline-block;border-radius:999px;padding:2px 9px;font-weight:800;font-size:.78rem}
.conf.haut{background:rgba(46,229,157,.16);color:#2EE59D}.conf.moyen{background:rgba(255,201,77,.16);color:#FFC94D}
.conf.bas{background:rgba(255,107,107,.16);color:#FF6B6B}
.fiab{display:inline-block;margin-left:6px;border-radius:999px;padding:2px 8px;font-weight:700;font-size:.74rem;background:rgba(120,170,255,.14);color:#9CC2FF}
.prem{display:inline-block;background:linear-gradient(90deg,#FFC94D,#FF9F43);color:#0E1621;border-radius:999px;padding:1px 9px;font-size:.7rem;font-weight:800;margin-left:6px;vertical-align:2px}
.vedette-tip{background:linear-gradient(135deg,#1B2B3F,#163A33);border:1px solid #2E5A4C;border-radius:18px;padding:14px 16px;margin:8px 0}
.vedette-tip h4{margin:0 0 6px;padding:0;font-size:.95rem;color:#2EE59D;text-transform:uppercase;letter-spacing:.05em}
.mini-cote{display:inline-block;margin-left:6px;color:var(--or);font-weight:700}
.res{display:inline-grid;place-items:center;width:22px;height:22px;border-radius:50%;font-weight:900;font-size:.8rem;margin-left:6px}
.res.ok{background:#2EE59D;color:#0E1621}.res.ko{background:#FF6B6B;color:#0E1621}
.legende{display:flex;gap:14px;flex-wrap:wrap;font-size:.75rem;color:var(--doux);margin:2px 0 6px}
.legende i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:5px;vertical-align:-1px}
.perf{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:8px;margin:6px 0 10px}
.perf div{background:var(--carte);border:1px solid var(--bord);border-radius:14px;padding:10px 12px;font-size:.75rem;color:var(--doux)}
.perf b{display:block;font-size:1.3rem;color:var(--texte)}
[data-go]{cursor:pointer}.lm[data-go]:hover,.carte[data-go]:hover{border-color:#2E5A4C;background:#1A2736}
.eq-go{border-bottom:1px dashed rgba(143,163,184,.6)}.eq-go:hover{color:var(--menthe)}
div[data-testid="stElementContainer"]:has(.ap-cookie),div[data-testid="stElementContainer"]:has(iframe[height="0"]){display:none}
@media(max-width:600px){.hero h1{font-size:1.4rem}.carte .corps{gap:10px}.anneau{width:54px;height:54px}
 .anneau span{width:42px;height:42px;font-size:.85rem}.equipes{font-size:.95rem}
 .lm{grid-template-columns:44px minmax(80px,1fr) minmax(0,48%);gap:8px;padding:9px 10px}.lm .pr b{font-size:.8rem}}
</style>
""", unsafe_allow_html=True)


def css_pages():
    st.markdown("""<style>
.land{background:radial-gradient(120% 140% at 90% 0%,#17604A 0%,#133B44 40%,#0F1B2A 100%);color:#fff;border-radius:24px;
  border:1px solid #24344A;padding:clamp(22px,5vw,44px);position:relative;overflow:hidden;margin-bottom:18px}
.land h1{color:#fff;font-size:clamp(1.8rem,5vw,2.8rem);line-height:1.05;margin:0 0 10px;padding:0}
.land h1 em{font-style:normal;color:#2EE59D}
.land p{font-size:1.05rem;color:#B8C7D6;max-width:540px;margin:0}
.land .terrain{position:absolute;right:-40px;bottom:-40px;width:300px;height:300px;border:2px solid rgba(46,229,157,.18);border-radius:50%}
.land .terrain:after{content:"";position:absolute;left:50%;top:-200px;bottom:-200px;border-left:2px solid rgba(46,229,157,.12)}
.land .chiffres{display:flex;gap:26px;flex-wrap:wrap;margin-top:22px}
.land .chiffres div{font-size:.8rem;color:#8FA3B8}.land .chiffres b{display:block;font-size:1.6rem;color:#fff}
.atouts{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,230px),1fr));gap:12px;margin:8px 0 18px}
.atout{background:#17222F;border:1px solid #24344A;border-radius:16px;padding:16px}
.atout b{display:block;font-size:1.02rem;margin-bottom:4px;color:#E6EDF3}.atout span{font-size:.9rem;color:#8FA3B8}
.etapes{counter-reset:e;display:grid;gap:10px;margin:8px 0 18px}
.etape{background:#17222F;border-radius:14px;padding:12px 14px 12px 54px;position:relative;border:1px solid #24344A}
.etape:before{counter-increment:e;content:counter(e);position:absolute;left:14px;top:12px;width:28px;height:28px;border-radius:50%;
  background:#2EE59D;color:#0E1621;display:grid;place-items:center;font-weight:800}
.offres{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr));gap:12px;margin:10px 0}
.offre{background:#17222F;border:1px solid #24344A;border-radius:18px;padding:18px}
.offre.vedette{border:2px solid #2EE59D;box-shadow:0 8px 28px rgba(46,229,157,.12)}
.offre h3{margin:0;font-size:1.05rem;padding:0}.offre .prix{font-size:1.8rem;font-weight:800;color:#E6EDF3;margin:6px 0 0}
.offre .per{font-size:.8rem;color:#8FA3B8}.offre ul{padding-left:18px;margin:10px 0 0;font-size:.9rem}
.tag{display:inline-block;background:#2EE59D;color:#0E1621;border-radius:999px;padding:2px 10px;font-size:.72rem;font-weight:800;margin-bottom:6px}
.alerte18{background:#1D2A3A;border:1px solid #24344A;color:#E6EDF3;border-radius:14px;padding:12px 16px;font-size:.88rem;margin:14px 0}
.alerte18 b{color:#FFC94D}
.doc h3{margin-top:1.2rem}
</style>""", unsafe_allow_html=True)


def bandeau_18():
    st.markdown("<div class='alerte18'><b>18+</b> · Les paris sportifs comportent des risques : endettement, "
                "isolement, dépendance. Ne mise que ce que tu peux te permettre de perdre. Aucun pronostic n'est garanti. "
                "Besoin d'aide ? Consulte la rubrique Jeu responsable de la page Infos.</div>", unsafe_allow_html=True)
