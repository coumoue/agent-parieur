"""Mentions légales et conditions générales d'utilisation."""
import streamlit as st

import acces
import config_app as CFG
import theme

st.title("Mentions légales et conditions d'utilisation")
if acces.admin():
    st.warning("(Visible par l'admin uniquement) Modèle à faire relire par un juriste ; compléter les champs dans config_app.py.")
_ed = [l for l, v in ((f"{CFG.RAISON_SOCIALE}" + (f" ({CFG.FORME_JURIDIQUE})" if CFG.rempli(CFG.FORME_JURIDIQUE) else ""), CFG.RAISON_SOCIALE),
                       (f"RCCM : {CFG.RCCM}", CFG.RCCM), (f"Compte contribuable : {CFG.COMPTE_CONTRIBUABLE}", CFG.COMPTE_CONTRIBUABLE),
                       (f"Siège : {CFG.ADRESSE}", CFG.ADRESSE), (f"Responsable de la publication : {CFG.RESPONSABLE_PUBLICATION}", CFG.RESPONSABLE_PUBLICATION),
                       (f"Contact : {CFG.EMAIL_CONTACT}", CFG.EMAIL_CONTACT)) if CFG.rempli(v)]
EDITEUR = "\n".join(f"- {l}" for l in _ed) or f"- {CFG.NOM_APP}"
st.markdown(f"""
### Éditeur
{EDITEUR}

### Hébergement
{CFG.HEBERGEUR}

### Conditions générales d'utilisation

**1. Objet.** {CFG.NOM_APP} fournit des analyses statistiques et des pronostics sur des matchs de football. Le service ne
prend aucun pari, ne détient aucun fonds de joueur et n'est pas un opérateur de jeux.

**2. Accès.** Le service est réservé aux personnes majeures (18 ans et plus). En l'utilisant, tu déclares avoir l'âge
requis et respecter la loi de ton pays sur les paris sportifs.

**3. Absence de garantie.** Les pronostics sont des estimations de probabilité. Ils ne garantissent aucun résultat ni
aucun gain et ne constituent pas un conseil financier. Les décisions de pari relèvent de ta seule responsabilité.
Les performances passées affichées ne préjugent pas des performances futures.

**4. Données sportives.** Les résultats et cotes proviennent de sources publiques et peuvent contenir des erreurs ou
des retards. Les cotes marquées « estimées » sont calculées par le service et peuvent différer des cotes proposées par
les opérateurs.

**5. Abonnements.** Les offres payantes, leurs prix et leur durée sont indiqués sur la page Tarifs. Les abonnements sont
sans engagement. Une période commencée est due. Les modalités de remboursement sont précisées lors du paiement.

**6. Propriété intellectuelle.** Les textes, analyses, logiciels et éléments graphiques du service sont protégés. Toute
reproduction ou revente des pronostics sans autorisation est interdite.

**7. Responsabilité.** L'éditeur ne peut être tenu responsable des pertes liées à des paris, d'une interruption du service
ou d'erreurs dans les données de tiers.

**8. Droit applicable.** Les présentes conditions sont soumises au droit ivoirien. Tout litige relève des tribunaux
d'Abidjan, après tentative de règlement amiable.
""")
theme.bandeau_18()
