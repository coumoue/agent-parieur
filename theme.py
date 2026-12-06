"""Styles communs à toutes les pages."""
import streamlit as st


def appliquer():
    _css()


def _css():
    st.markdown("""
<style>
.block-container{padding-top:1rem;max-width:820px}
.hero{background:linear-gradient(135deg,#0B6B3A 0%,#0B8F4D 55%,#16A35C 100%);color:#fff;
  border-radius:18px;padding:20px 22px;margin-bottom:14px;position:relative;overflow:hidden}
.hero:after{content:"";position:absolute;right:-60px;top:-60px;width:220px;height:220px;border-radius:50%;
  border:2px solid rgba(255,255,255,.18)}
.hero:before{content:"";position:absolute;right:50px;top:0;bottom:0;border-left:2px solid rgba(255,255,255,.14)}
.hero h1{color:#fff;font-size:1.9rem;margin:0 0 4px;padding:0;line-height:1.1}
.hero p{margin:0;opacity:.9;font-size:.95rem}
.hero .kpis{display:flex;gap:22px;flex-wrap:wrap;margin-top:14px}
.hero .kpis div{font-size:.78rem;opacity:.85}.hero .kpis b{display:block;font-size:1.35rem;opacity:1}
.carte{background:#fff;border:1px solid #DCE6DC;border-radius:16px;padding:14px 16px;margin:10px 0 4px;
  box-shadow:0 1px 2px rgba(16,40,26,.05)}
.carte .haut{display:flex;justify-content:space-between;gap:10px;align-items:center;font-size:.8rem;color:#4B6355}
.badge{background:#E6F4EC;color:#0B6B3A;border-radius:999px;padding:2px 10px;font-weight:600;white-space:nowrap}
.carte .corps{display:flex;align-items:center;gap:14px;margin-top:8px}
.anneau{flex:none;width:62px;height:62px;border-radius:50%;display:grid;place-items:center;
  background:conic-gradient(#0B8F4D calc(var(--p)*1%),#E3EAE3 0)}
.anneau span{width:48px;height:48px;border-radius:50%;background:#fff;display:grid;place-items:center;
  font-weight:800;font-size:.95rem;color:#12241A}
.equipes{flex:1;font-weight:700;font-size:1.02rem;line-height:1.35;color:#12241A}
.equipes .f{display:inline-flex;gap:3px;margin-left:6px;vertical-align:middle}
.f i{width:16px;height:16px;border-radius:4px;font-size:10px;font-style:normal;color:#fff;display:inline-grid;place-items:center}
.f .V{background:#16A35C}.f .N{background:#9AA89F}.f .D{background:#D9534F}
.cote{flex:none;text-align:center;background:#12241A;color:#fff;border-radius:12px;padding:6px 12px}
.cote small{display:block;font-size:.65rem;opacity:.75}.cote b{font-size:1.15rem}
.details{display:flex;gap:16px;flex-wrap:wrap;margin-top:8px;font-size:.82rem;color:#4B6355}
.details b{color:#12241A}
.ticket{background:#12241A;color:#fff;border-radius:16px;padding:16px 18px;margin:8px 0}
.ticket .l{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}
.ticket small{opacity:.7;display:block;font-size:.75rem}.ticket b{font-size:1.4rem}
.ticket .warn{font-size:.78rem;opacity:.75;margin-top:8px}
.statut{border-radius:999px;padding:2px 10px;font-size:.78rem;font-weight:700}
.gagne{background:#DDF3E6;color:#0B6B3A}.perdu{background:#F8DEDD;color:#A3302C}.attente{background:#ECEFEA;color:#4B6355}
@media(max-width:600px){.hero h1{font-size:1.5rem}.carte .corps{gap:10px}.anneau{width:54px;height:54px}
 .anneau span{width:42px;height:42px;font-size:.85rem}.equipes{font-size:.95rem}}
</style>
""", unsafe_allow_html=True)
    st.markdown("""<style>
.pari{display:inline-block;background:#FFF4D6;color:#7A5200;border-radius:8px;padding:3px 9px;font-weight:700;
  font-size:.85rem;margin-top:8px}
.est{font-size:.62rem;opacity:.75;display:block}
.bar3{display:flex;height:22px;border-radius:7px;overflow:hidden;font-size:.72rem;font-weight:700;color:#fff;margin:4px 0 10px}
.bar3 div{display:grid;place-items:center;min-width:0}
</style>""", unsafe_allow_html=True)




def css_pages():
    st.markdown("""<style>
.land{background:radial-gradient(120% 140% at 85% 10%,#16A35C 0%,#0B8F4D 35%,#0A5A31 100%);color:#fff;border-radius:22px;
  padding:clamp(22px,5vw,44px);position:relative;overflow:hidden;margin-bottom:18px}
.land h1{color:#fff;font-size:clamp(1.8rem,5vw,2.8rem);line-height:1.05;margin:0 0 10px;padding:0}
.land p{font-size:1.05rem;opacity:.92;max-width:540px;margin:0}
.land .terrain{position:absolute;right:-40px;bottom:-40px;width:300px;height:300px;border:2px solid rgba(255,255,255,.18);border-radius:50%}
.land .terrain:after{content:"";position:absolute;left:50%;top:-200px;bottom:-200px;border-left:2px solid rgba(255,255,255,.14)}
.land .chiffres{display:flex;gap:26px;flex-wrap:wrap;margin-top:22px}
.land .chiffres div{font-size:.8rem;opacity:.85}.land .chiffres b{display:block;font-size:1.6rem;opacity:1}
.atouts{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,230px),1fr));gap:12px;margin:8px 0 18px}
.atout{background:#fff;border:1px solid #DCE6DC;border-radius:16px;padding:16px}
.atout b{display:block;font-size:1.02rem;margin-bottom:4px;color:#12241A}.atout span{font-size:.9rem;color:#4B6355}
.etapes{counter-reset:e;display:grid;gap:10px;margin:8px 0 18px}
.etape{background:#fff;border-radius:14px;padding:12px 14px 12px 54px;position:relative;border:1px solid #DCE6DC}
.etape:before{counter-increment:e;content:counter(e);position:absolute;left:14px;top:12px;width:28px;height:28px;border-radius:50%;
  background:#0B8F4D;color:#fff;display:grid;place-items:center;font-weight:800}
.offres{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr));gap:12px;margin:10px 0}
.offre{background:#fff;border:1px solid #DCE6DC;border-radius:18px;padding:18px}
.offre.vedette{border:2px solid #0B8F4D;box-shadow:0 6px 20px rgba(11,143,77,.15)}
.offre h3{margin:0;font-size:1.05rem;padding:0}.offre .prix{font-size:1.8rem;font-weight:800;color:#12241A;margin:6px 0 0}
.offre .per{font-size:.8rem;color:#4B6355}.offre ul{padding-left:18px;margin:10px 0 0;font-size:.9rem}
.tag{display:inline-block;background:#0B8F4D;color:#fff;border-radius:999px;padding:2px 10px;font-size:.72rem;font-weight:700;margin-bottom:6px}
.alerte18{background:#12241A;color:#fff;border-radius:14px;padding:12px 16px;font-size:.88rem;margin:14px 0}
.alerte18 b{color:#FFD166}
.doc h3{margin-top:1.2rem}
</style>""", unsafe_allow_html=True)


def bandeau_18():
    st.markdown("<div class='alerte18'><b>18+</b> · Les paris sportifs comportent des risques : endettement, "
                "isolement, dépendance. Ne mise que ce que tu peux te permettre de perdre. Aucun pronostic n'est garanti. "
                "Besoin d'aide ? Consulte la page Jeu responsable.</div>", unsafe_allow_html=True)
