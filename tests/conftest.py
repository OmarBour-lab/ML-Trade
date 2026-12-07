"""Modèle et prix synthétiques : les tests tournent sans les données DVC (CI)."""
import json

import numpy as np
import pandas as pd
import pytest
from sklearn.calibration import CalibratedClassifierCV
from sklearn.frozen import FrozenEstimator
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.features import construire_jeu
from src.modeles import colonnes_variables
from src.parametres import lire_parametres

P = lire_parametres()


@pytest.fixture(scope="session")
def prix_synthetiques():
    """Marches aléatoires (graine fixe) pour les 12 actions et l'indice."""
    rng = np.random.default_rng(0)
    dates = pd.bdate_range("2020-01-01", periods=500, name="date")
    colonnes = P["actions"] + [P["indice"]]
    rendements = rng.normal(0, 0.015, size=(len(dates), len(colonnes)))
    return pd.DataFrame(100 * np.exp(np.cumsum(rendements, axis=0)), index=dates, columns=colonnes)


@pytest.fixture(scope="session")
def jeu_synthetique(prix_synthetiques):
    jeu = construire_jeu(prix_synthetiques, P)
    return jeu[colonnes_variables(jeu)], jeu["etiquette"]


def calibre(modele, X, y):
    """Même montage que le pipeline : ajustement sur le début, calibration sur la fin."""
    moitie = len(X) // 2
    modele.fit(X.iloc[:moitie], y.iloc[:moitie])
    return CalibratedClassifierCV(FrozenEstimator(modele), method="sigmoid").fit(X.iloc[moitie:], y.iloc[moitie:])


@pytest.fixture(scope="session")
def modele_lineaire(jeu_synthetique):
    return calibre(make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)), *jeu_synthetique)


@pytest.fixture(scope="session")
def dossier_modeles(tmp_path_factory, modele_lineaire, prix_synthetiques):
    """Dossier au même format que `models/` + prix.csv, comme dans l'image Docker."""
    import skops.io as sio

    dossier = tmp_path_factory.mktemp("models")
    sio.dump(modele_lineaire, dossier / "conseiller.skops")
    regles = {"frequences": [0.25, 0.5, 0.25], "conseiller": {"modele": "baseline", "seuil": 0.02}}
    (dossier / "conseiller.json").write_text(json.dumps(regles), encoding="utf-8")
    (dossier / "version.json").write_text(json.dumps({"conseiller": "test"}), encoding="utf-8")
    prix_synthetiques.to_csv(dossier / "prix.csv")
    return dossier
