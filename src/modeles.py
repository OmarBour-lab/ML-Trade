"""Sauvegarde et chargement des modèles avec skops (jamais pickle ni joblib)."""
import json

import skops.io as sio

from src.parametres import RACINE

DOSSIER = RACINE / "models"
REGLES = DOSSIER / "conseiller.json"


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


def sauver_regles(regles):
    """Fréquences de base, seuils et modèle retenu (utiles à l'API)."""
    DOSSIER.mkdir(exist_ok=True)
    REGLES.write_text(json.dumps(regles, indent=2), encoding="utf-8")


def charger_regles():
    return json.loads(REGLES.read_text(encoding="utf-8"))


def colonnes_variables(df):
    return [c for c in df.columns if c not in ("date", "action", "etiquette")]
