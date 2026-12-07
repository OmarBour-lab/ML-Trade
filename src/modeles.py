"""Sauvegarde et chargement des modèles avec skops (jamais pickle ni joblib)."""
import skops.io as sio

from src.parametres import RACINE

DOSSIER = RACINE / "models"


def sauver_modele(modele, nom):
    DOSSIER.mkdir(exist_ok=True)
    sio.dump(modele, DOSSIER / f"{nom}.skops")


def charger_modele(nom):
    """Charge un modèle produit par ce projet.

    skops refuse par défaut les types qu'il ne connaît pas (LightGBM, XGBoost…) ;
    on accepte ceux listés dans le fichier, puisqu'il vient de notre propre pipeline.
    """
    chemin = DOSSIER / f"{nom}.skops"
    return sio.load(chemin, trusted=sio.get_untrusted_types(file=chemin))


def colonnes_variables(df):
    return [c for c in df.columns if c not in ("date", "action", "etiquette")]
