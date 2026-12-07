"""Étape DVC `entrainer_conseiller`.

- Apprentissage : ajustement des modèles.
- Validation (dernière année purgée avant le test) : TOUS les choix — réglages
  FLAML, calibration, seuil de la règle, modèle retenu.
- Le test n'est jamais lu ici.

Règle de validation (projet.md) : le conseiller FLAML n'est retenu que s'il bat
la baseline d'au moins `marge_validation` en F1 macro ET a un Sharpe au backtest
au moins égal. Sinon, la baseline devient le modèle « conseiller » retenu.
"""
import json

import pandas as pd
from flaml import AutoML, tune
from sklearn.calibration import CalibratedClassifierCV
from sklearn.frozen import FrozenEstimator
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.backtest import backtester, lire_prix
from src.modeles import colonnes_variables, sauver_modele, sauver_regles
from src.parametres import RACINE, lire_parametres
from src.regle import choisir_seuil, f1_regle, frequences_de_base


def espace_borne(f):
    """Bornes de la recherche FLAML (évite par ex. learning_rate = 1,0)."""
    commun = {
        "learning_rate": {"domain": tune.loguniform(lower=1 / 1024, upper=f["learning_rate_max"]), "init_value": 0.05},
        "n_estimators": {
            "domain": tune.lograndint(lower=4, upper=f["n_estimators_max"]),
            "init_value": 4, "low_cost_init_value": 4,
        },
    }
    lgbm = dict(
        commun,
        min_child_samples={
            "domain": tune.lograndint(lower=f["min_child_samples_min"], upper=10 * f["min_child_samples_min"]),
            "init_value": f["min_child_samples_min"],
        },
        # valeurs fixes : résultat identique malgré plusieurs threads
        deterministic={"domain": True},
        force_row_wise={"domain": True},
    )
    return {"lgbm": lgbm, "xgboost": commun}


def chercher_flaml(estimateur, Xa, ya, Xv, yv, p):
    """Recherche FLAML pour un seul estimateur, nombre d'essais fixe : reproductible."""
    automl = AutoML()
    automl.fit(
        X_train=Xa, y_train=ya, X_val=Xv, y_val=yv,
        task="classification",
        metric="macro_f1",
        estimator_list=[estimateur],
        custom_hp={estimateur: espace_borne(p["flaml"])[estimateur]},
        time_budget=-1,
        max_iter=p["flaml"]["max_iter"],
        eval_method="holdout",
        retrain_full=False,  # le modèle reste ajusté sur l'apprentissage seul
        sample=False,  # pas d'échantillonnage dépendant du temps de calcul
        seed=p["graine"],
        n_jobs=p["flaml"]["n_jobs"],
        mlflow_logging=False,  # MLflow arrive à l'étape 2
        verbose=3,  # une ligne par essai
    )
    return automl.model.estimator, {
        "configuration": automl.best_config,
        "f1_macro_brut_validation": round(1 - automl.best_loss, 4),
    }


def calibrer(modele, Xv, yv):
    """Calibration sigmoïde sur la validation (modèle déjà ajusté, gelé)."""
    return CalibratedClassifierCV(FrozenEstimator(modele), method="sigmoid").fit(Xv, yv)


def juger(nom, modele, validation, prix, frequences, p):
    """Seuil choisi sur la validation, puis F1 de la règle et backtest sur la validation."""
    Xv, yv = validation[colonnes_variables(validation)], validation["etiquette"].values
    probas = modele.predict_proba(Xv)
    seuil = choisir_seuil(yv, probas, frequences, p["seuil_confiance"])
    backtest, _ = backtester(validation, prix, modele, frequences, seuil, p)
    return {
        "modele": nom,
        "seuil": seuil,
        "f1_macro_regle": round(f1_regle(yv, probas, frequences, seuil), 4),
        "sharpe_backtest": backtest["sharpe"],
        "backtest": backtest,
    }


if __name__ == "__main__":
    p = lire_parametres()
    dossier = RACINE / "data" / "features"
    apprentissage = pd.read_parquet(dossier / "apprentissage.parquet")
    validation = pd.read_parquet(dossier / "validation.parquet")
    prix = lire_prix()
    colonnes = colonnes_variables(apprentissage)
    Xa, ya = apprentissage[colonnes], apprentissage["etiquette"]
    Xv, yv = validation[colonnes], validation["etiquette"]
    frequences = frequences_de_base(ya.values).round(4).tolist()

    baseline = calibrer(
        make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, random_state=p["graine"])).fit(Xa, ya),
        Xv, yv,
    )
    jugement_baseline = juger("baseline", baseline, validation, prix, frequences, p)

    candidats = []
    for estimateur in p["flaml"]["estimateurs"]:
        modele, recherche = chercher_flaml(estimateur, Xa, ya, Xv, yv, p)
        calibre = calibrer(modele, Xv, yv)
        jugement = juger(f"flaml_{estimateur}", calibre, validation, prix, frequences, p)
        candidats.append((calibre, dict(jugement, recherche=recherche)))
    flaml_modele, jugement_flaml = max(candidats, key=lambda c: c[1]["f1_macro_regle"])

    accepte = (
        jugement_flaml["f1_macro_regle"] >= jugement_baseline["f1_macro_regle"] + p["marge_validation"]
        and jugement_flaml["sharpe_backtest"] >= jugement_baseline["sharpe_backtest"]
    )
    retenu, jugement_retenu = (flaml_modele, jugement_flaml) if accepte else (baseline, jugement_baseline)

    sauver_modele(retenu, "conseiller")
    sauver_modele(baseline, "baseline")
    sauver_regles({
        "frequences": frequences,
        "conseiller": {"modele": jugement_retenu["modele"], "seuil": jugement_retenu["seuil"]},
        "baseline": {"modele": "baseline", "seuil": jugement_baseline["seuil"]},
    })

    rapport = {
        "modele_retenu": jugement_retenu["modele"],
        "flaml_accepte": accepte,
        "raison": (
            "le meilleur candidat FLAML bat la baseline (F1 + marge et Sharpe)" if accepte
            else "le meilleur candidat FLAML ne bat pas la baseline : la baseline est retenue (règle de validation)"
        ),
        "baseline": jugement_baseline,
        "candidats_flaml": [c[1] for c in candidats],
    }
    (RACINE / "metriques").mkdir(exist_ok=True)
    (RACINE / "metriques" / "validation.json").write_text(json.dumps(rapport, indent=2), encoding="utf-8")
    print(json.dumps(rapport, indent=2))
