"""Étape DVC `evaluer` : métriques du conseiller et de la baseline sur la période de test."""
import json

import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.metrics import f1_score

from src.features import CLASSES
from src.modeles import charger_modele, colonnes_variables
from src.parametres import RACINE, lire_parametres


def avis(probas, seuil_confiance):
    """Classe la plus probable, ou -1 (« pas d'avis ») si sa probabilité est trop faible."""
    classe = probas.argmax(axis=1)
    return np.where(probas.max(axis=1) < seuil_confiance, -1, classe)


def brier_multiclasse(y, probas):
    un_chaud = np.eye(probas.shape[1])[y]
    return float(((probas - un_chaud) ** 2).sum(axis=1).mean())


def evaluer(y, probas, seuil_confiance):
    a = avis(probas, seuil_confiance)
    sur = a >= 0
    return {
        "f1_macro": round(f1_score(y, probas.argmax(axis=1), average="macro"), 4),
        "brier": round(brier_multiclasse(y, probas), 4),
        "taux_pas_d_avis": round(float(1 - sur.mean()), 4),
        "f1_macro_avec_avis": round(f1_score(y[sur], a[sur], average="macro"), 4) if sur.any() else None,
    }


def courbe_fiabilite(nom, y, probas):
    lignes = []
    for k, classe in CLASSES.items():
        observe, predit = calibration_curve(y == k, probas[:, k], n_bins=10, strategy="quantile")
        lignes += [
            {"modele": nom, "classe": classe, "proba_predite": round(pp, 4), "frequence_observee": round(fo, 4)}
            for pp, fo in zip(predit, observe)
        ]
    return lignes


if __name__ == "__main__":
    p = lire_parametres()
    test = pd.read_parquet(RACINE / "data" / "features" / "test.parquet")
    X, y = test[colonnes_variables(test)], test["etiquette"].values
    metriques, fiabilite = {}, []
    for nom in ("conseiller", "baseline"):
        probas = charger_modele(nom).predict_proba(X)
        metriques[nom] = evaluer(y, probas, p["seuil_confiance"])
        fiabilite += courbe_fiabilite(nom, y, probas)

    (RACINE / "metriques").mkdir(exist_ok=True)
    (RACINE / "metriques" / "evaluation.json").write_text(json.dumps(metriques, indent=2), encoding="utf-8")
    (RACINE / "plots").mkdir(exist_ok=True)
    pd.DataFrame(fiabilite).to_csv(RACINE / "plots" / "fiabilite.csv", index=False)
    print(json.dumps(metriques, indent=2))
