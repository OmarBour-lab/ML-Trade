"""Lecture des paramètres du projet (params.yaml)."""
from pathlib import Path

import yaml

RACINE = Path(__file__).resolve().parent.parent


def lire_parametres(chemin=RACINE / "params.yaml"):
    with open(chemin, encoding="utf-8") as f:
        return yaml.safe_load(f)
