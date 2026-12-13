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

# ----------------------------------------------------------------------------- alerte : code partagé
if acces.base_active():
    try:
        suspects = acces.codes_suspects()
    except Exception:
        suspects = []                          # table codes_appareils absente ou base injoignable
    if s.get("msg_alerte"):
        st.success(s.pop("msg_alerte"))
    if suspects:
        try:
            noms = {c["code"]: c.get("client") for c in acces.codes_crees()}
        except Exception:
            noms = {}
        st.error(f"⚠️ {len(suspects)} code(s) utilisé(s) sur plusieurs appareils : sans doute partagé(s). "
                 "Un code = une seule personne. À toi de décider : bloquer, ou ignorer si c'est normal "
                 "(ex. le client a changé de téléphone).")
        for i, x in enumerate(suspects):
            def _h(t):
                return str(t)[:16].replace("T", " ") if t else "?"
            client = noms.get(x["code"]) or "client inconnu"
            c1, c2, c3 = st.columns([3, 1, 1])
            c1.markdown(f"**{acces.formater(x['code'])}** ({client}) : **{x['appareils']} appareils**, "
                        f"dernière ouverture {_h(x['derniere'])} (GMT)")
            if c2.button("⛔ Bloquer", key=f"al_b_{i}", width="stretch"):
                try:
                    acces.bloquer(x["code"])
                except Exception as e:
                    st.error(f"Échec : {e}")
                else:
                    s["msg_alerte"] = f"{acces.formater(x['code'])} bloqué : le client est déconnecté dans la minute."
                    st.rerun()
            if c3.button("Ignorer", key=f"al_i_{i}", width="stretch"):
                try:
                    acces.ignorer_alerte(x["code"])
                except Exception as e:
                    st.error(f"Échec : {e}")
                else:
                    s["msg_alerte"] = (f"Alerte ignorée pour {acces.formater(x['code'])}. Elle reviendra si un autre "
                                       "appareil ouvre ce code.")
                    st.rerun()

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
        pb = acces.enregistrer_code(code, client.strip(), debut, fin)
    if pb and acces.base_active():
        st.warning(f"Code créé, mais pas ajouté à l'historique ({pb}). Si la table codes_crees manque, colle le "
                   "fichier supabase.sql dans Supabase (SQL Editor > New query > Run).")
if s.codes_crees:
    st.markdown(f"Dernier code : ")
    st.code(s.codes_crees[0]["Code"], language=None)
    st.caption(f"Valable jusqu'au {s.codes_crees[0]['Fin']}. Envoie-le au client (WhatsApp, SMS).")
    df = pd.DataFrame(s.codes_crees)
    st.dataframe(df, hide_index=True, width="stretch")
    st.download_button("Télécharger la liste (à garder dans tes dossiers)", df.to_csv(index=False, sep=";").encode("utf-8-sig"),
                       f"codes_{date.today():%Y%m%d}.csv", "text/csv", width="stretch")
    st.caption("Les codes sont aussi gardés dans l'historique plus bas (si la base est branchée).")

st.subheader("Historique des codes créés")
if not acces.base_active():
    st.warning("Historique indisponible : la base n'est pas branchée (SUPABASE_URL et SUPABASE_CLE dans les secrets).")
else:
    try:
        C, err_h = acces.codes_crees(), None
    except Exception as e:
        C, err_h = [], e
    if err_h is not None:
        st.error("Historique indisponible. Si la table codes_crees n'existe pas encore, colle le fichier supabase.sql "
                 f"dans Supabase (SQL Editor > New query > Run), une seule fois. Détail : {err_h}")
    try:
        U_h = {u["code"]: u for u in acces.codes_utilises()}
    except Exception:
        U_h = {}
    bloques = acces.codes_bloques()
    try:
        appareils = acces.appareils_par_code()
    except Exception:
        appareils = None                       # table codes_appareils pas encore créée
    connectes = acces.connectes_par_code()
    connus = {c["code"] for c in C}
    # Codes créés avant l'historique mais déjà activés par un client : on les retrouve dans codes_utilises.
    anciens = [{"code": k, "client": None, "debut": None, "fin": u.get("fin"), "cree_le": None}
               for k, u in U_h.items() if k not in connus]

    def _statut(c):
        fin = c.get("fin")
        if c["code"] in bloques:
            return "⛔ Bloqué"
        if fin and date.fromisoformat(str(fin)[:10]) < date.today():
            return "⌛ Expiré"
        return "✅ Utilisé (actif)" if c["code"] in U_h else "🕓 Pas encore utilisé"

    def _jj(x):
        return date.fromisoformat(str(x)[:10]).strftime("%d/%m/%Y") if x else ""

    lignes = [{"Code": acces.formater(c["code"]), "Client": c.get("client") or "",
               "Créé le": _jj(c.get("cree_le")) or "avant l'historique", "Début": _jj(c.get("debut")),
               "Fin": _jj(c.get("fin")), "Statut": _statut(c),
               "Activé le": _jj((U_h.get(c["code"]) or {}).get("cree_le")),
               "Connectés maintenant": connectes.get(c["code"], 0),
               "Appareils différents": (appareils or {}).get(c["code"], 0) if appareils is not None else None}
              for c in C + anciens]
    if lignes:
        df_h = pd.DataFrame(lignes)
        f1, f2 = st.columns(2)
        cherche = f1.text_input("Rechercher (code ou client)", key="hist_cherche")
        statuts = f2.multiselect("Statut", sorted(df_h["Statut"].unique()), key="hist_statut")
        vue = df_h
        if cherche.strip():
            q = cherche.strip().lower()
            vue = vue[vue["Code"].str.lower().str.replace("-", "").str.contains(q.replace("-", ""), regex=False)
                      | vue["Client"].str.lower().str.contains(q, regex=False)]
        if statuts:
            vue = vue[vue["Statut"].isin(statuts)]
        n = df_h["Statut"].value_counts()
        st.caption(f"{len(df_h)} code(s) : " + ", ".join(f"{k} {v}" for k, v in n.items()))
        st.dataframe(vue, hide_index=True, width="stretch")
        st.caption("Connectés maintenant : appareils actifs sur ce code dans les 5 dernières minutes (avec la base, un "
                   "seul appareil peut rester connecté : un 2e chiffre veut dire que le code vient d'être ouvert ailleurs). "
                   "Appareils différents : téléphones ou navigateurs qui ont ouvert le code depuis le début ; "
                   "2 ou plus déclenche l'alerte en haut de la page.")
        if appareils is None:
            st.caption("Le nombre d'appareils différents sera compté dès que la table codes_appareils sera créée "
                       "(fichier supabase.sql).")
        st.download_button("Télécharger l'historique", vue.to_csv(index=False, sep=";").encode("utf-8-sig"),
                           f"historique_codes_{date.today():%Y%m%d}.csv", "text/csv", width="stretch")
        if anciens:
            st.caption("« avant l'historique » : code créé avant cette fonction, retrouvé parce qu'un client l'a activé "
                       "(nom du client et date de création inconnus). Les anciens codes jamais activés ne sont pas "
                       "récupérables.")
        if C:
            with st.expander("Modifier le nom du client d'un code"):
                choix = st.selectbox("Code", [acces.formater(c["code"]) for c in C], key="hist_code")
                nouveau = st.text_input("Client (nom ou téléphone)", key="hist_client")
                if st.button("Enregistrer"):
                    try:
                        acces.modifier_note(choix, nouveau.strip())
                    except Exception as e:
                        st.error(f"Échec : {e}")
                    else:
                        st.rerun()
    elif err_h is None:
        st.caption("Aucun code dans l'historique pour l'instant : les prochains codes créés apparaîtront ici.")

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

st.subheader("Bloquer ou débloquer un code")
if not acces.base_active():
    st.write("Sans base : dans Streamlit, Manage app > Settings > Secrets, ajoute le code à la liste CODES_BLOQUES, par exemple :")
    st.code('CODES_BLOQUES = ["ABCD-EFGH-IJKL-MNOP"]', language="toml")
else:
    cb = st.text_input("Code à bloquer ou débloquer", key="bloc_code")
    b1, b2 = st.columns(2)
    act = "bloquer" if b1.button("⛔ Bloquer ce code", width="stretch") else (
        "debloquer" if b2.button("Débloquer ce code", width="stretch") else None)
    if act and cb.strip():
        try:
            acces.bloquer(cb, act == "bloquer")
        except Exception as e:
            st.error("Code invalide : vérifie qu'il est bien recopié." if isinstance(e, ValueError) else
                     f"Échec : {e}. Si la table codes_crees manque, colle le fichier supabase.sql dans Supabase.")
        else:                                  # message gardé : l'historique au-dessus est réaffiché à jour
            s["msg_bloc"] = (f"{acces.formater(cb)} bloqué : le client est déconnecté dans la minute et ne peut plus "
                             "l'utiliser." if act == "bloquer" else f"{acces.formater(cb)} débloqué : le client peut de "
                             "nouveau l'utiliser.")
            st.rerun()
    if s.get("msg_bloc"):
        st.success(s.pop("msg_bloc"))
    st.caption("Les codes listés dans CODES_BLOQUES (secrets Streamlit) restent bloqués même ici.")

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
