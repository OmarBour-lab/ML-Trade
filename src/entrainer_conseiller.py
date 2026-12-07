"""Étape DVC `entrainer_conseiller` : baseline (régression logistique) et conseiller
(FLAML puis calibration), sur la période d'entraînement uniquement."""
import json

import pandas as pd
from flaml import AutoML
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.decoupage import DecoupageTemporel
from src.modeles import colonnes_variables, sauver_modele
from src.parametres import RACINE, lire_parametres


def entrainer_baseline(X, y, p):
    modele = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, random_state=p["graine"]))
    return modele.fit(X, y)


def entrainer_conseiller(X, y, decoupage, p):
    """Recherche FLAML (plis walk-forward purgés), puis calibration isotonique
    sur les mêmes plis."""
    automl = AutoML()
    automl.fit(
        X, y,
        task="classification",
        metric="macro_f1",
        time_budget=p["flaml"]["temps_budget"],
        estimator_list=p["flaml"]["estimateurs"],
        eval_method="cv",
        split_type=decoupage,
        seed=p["graine"],
        mlflow_logging=False,  # MLflow arrive à l'étape 2
        verbose=0,
    )
    calibre = CalibratedClassifierCV(
        clone(automl.model.estimator), method="isotonic", cv=list(decoupage.split())
    )
    calibre.fit(X, y)
    resume = {
        "estimateur": automl.best_estimator,
        "configuration": automl.best_config,
        "f1_macro_validation": round(1 - automl.best_loss, 4),
    }
    return calibre, resume


if __name__ == "__main__":
    p = lire_parametres()
    entrainement = pd.read_parquet(RACINE / "data" / "features" / "entrainement.parquet")
    X, y = entrainement[colonnes_variables(entrainement)], entrainement["etiquette"]
    decoupage = DecoupageTemporel(entrainement["date"].values, p["decoupage"]["n_plis"], p["purge"])

    sauver_modele(entrainer_baseline(X, y, p), "baseline")
    conseiller, resume = entrainer_conseiller(X, y, decoupage, p)
    sauver_modele(conseiller, "conseiller")

    dossier = RACINE / "metriques"
    dossier.mkdir(exist_ok=True)
    (dossier / "entrainement.json").write_text(json.dumps(resume, indent=2), encoding="utf-8")
    print(json.dumps(resume, indent=2))
