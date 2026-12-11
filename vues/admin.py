"""Espace administrateur : création et vérification des codes d'activation (accès caché)."""
from datetime import date

import pandas as pd
import streamlit as st

import acces
from services import ap

if not acces.admin():
    st.stop()

st.title("Administration")
s = st.session_state
s.setdefault("codes_crees", [])

st.subheader("Créer un code Premium")
st.info("Avant de créer un code, vérifie dans ton appli Wave que les 5 000 F sont bien arrivés (nom, numéro, référence "
        "envoyés par le client sur WhatsApp).")
with st.form("nouveau_code"):
    a, b = st.columns(2)
    client = a.text_input("Client (nom ou téléphone)", placeholder="ex. Kouassi 07 00 00 00")
    debut = b.date_input("Début de l'abonnement", date.today(), format="DD/MM/YYYY")
    c, d = st.columns(2)
    jours = c.number_input("Durée (jours)", 1, 366, acces.DUREE_JOURS)
    nb = d.number_input("Nombre de codes", 1, 50, 1)
    go = st.form_submit_button("Créer", type="primary", width="stretch")
if go:
    for _ in range(int(nb)):
        code, fin = acces.creer_code(debut, int(jours))
        s.codes_crees.insert(0, {"Client": client, "Code": code, "Début": debut.strftime("%d/%m/%Y"),
                                 "Fin": fin.strftime("%d/%m/%Y"), "Créé le": date.today().strftime("%d/%m/%Y")})
if s.codes_crees:
    st.markdown(f"Dernier code : ")
    st.code(s.codes_crees[0]["Code"], language=None)
    st.caption(f"Valable jusqu'au {s.codes_crees[0]['Fin']}. Envoie-le au client (WhatsApp, SMS).")
    df = pd.DataFrame(s.codes_crees)
    st.dataframe(df, hide_index=True, width="stretch")
    st.download_button("Télécharger la liste (à garder dans tes dossiers)", df.to_csv(index=False, sep=";").encode("utf-8-sig"),
                       f"codes_{date.today():%Y%m%d}.csv", "text/csv", width="stretch")
    st.caption("La liste n'est pas conservée par l'appli : télécharge-la après chaque création.")

st.subheader("Vérifier un code")
v = st.text_input("Code à vérifier", key="verif")
if v.strip():
    fin, err = acces.verifier(v)
    if err:
        st.error(err)
    else:
        st.success(f"Code valable jusqu'au {fin:%d/%m/%Y} ({(fin - date.today()).days} jour(s) restant(s)).")

st.subheader("Codes utilisés")
if not acces.base_active():
    st.warning("La base des codes utilisés n'est pas branchée : un code peut encore servir à plusieurs personnes. "
               "Ajoute SUPABASE_URL et SUPABASE_CLE dans les secrets Streamlit.")
else:
    try:
        U = acces.codes_utilises()
    except Exception as e:
        U = None
        st.error(f"Base injoignable : {e}")
    if U is not None:
        if U:
            st.dataframe(pd.DataFrame([{"Code": acces._formater(__import__("base64").b32decode(u["code"] + "=" * (-len(u["code"]) % 8))),
                                        "Fin": u.get("fin"), "Activé le": str(u.get("cree_le", ""))[:16].replace("T", " "),
                                        "Dernière connexion": str(u.get("active_le", ""))[:16].replace("T", " ")} for u in U]),
                         hide_index=True, width="stretch")
        else:
            st.caption("Aucun code activé pour l'instant.")
        lib = st.text_input("Libérer un code (le client a changé de téléphone ou perdu son accès)", key="liberer")
        if st.button("Libérer ce code") and lib.strip():
            try:
                acces.liberer(lib); st.success("Code libéré : le client peut le saisir de nouveau.")
            except Exception as e:
                st.error(f"Échec : {e}")

with st.expander("Désactiver un code avant sa fin"):
    st.write("Dans Streamlit : Manage app > Settings > Secrets, ajoute le code à la liste CODES_BLOQUES, par exemple :")
    st.code('CODES_BLOQUES = ["ABCD-EFGH-IJKL-MNOP"]', language="toml")

if st.button("Quitter le mode administrateur"):
    s["admin"] = False
    st.rerun()

st.subheader("Données des coupes d'Europe")
for d, (nom, _) in ap.COUPES.items():
    n = len(ap.charger_resultats(d, ap.code_saison()))
    st.write(f"{nom} : {n} matchs joués chargés cette saison, {len(ap.calendrier_coupe(d))} à venir (14 jours).")
if ap.ESPN_ETAT["erreur"]:
    st.error(f"ESPN ne répond pas : {ap.ESPN_ETAT['erreur']}")

st.subheader("Données des autres championnats (ESPN et football-data)")
_ok = {d: len(ap.charger_resultats(d, ap.code_saison())) for d in list(ap.ESPN_LIGUES) + list(ap.FD_EXTRA)}
st.write(f"{sum(1 for n in _ok.values() if n)} compétitions sur {len(_ok)} ont des résultats cette saison "
         f"({sum(_ok.values())} matchs joués chargés).")
_vides = [ap.CHAMPIONNATS[d] for d, n in _ok.items() if not n]
if _vides:
    st.caption("Sans résultat pour l'instant (trêve, saison finie ou source indisponible) : " + ", ".join(_vides))
if ap.ESPN_LIGUES_ETAT["erreurs"]:
    st.caption("Dernières erreurs ESPN : " + " ; ".join(f"{k} : {v}" for k, v in list(ap.ESPN_LIGUES_ETAT["erreurs"].items())[:5]))
