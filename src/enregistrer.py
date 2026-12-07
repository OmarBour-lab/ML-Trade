"""Étape DVC `enregistrer` : suivi MLflow et registre du modèle `conseiller`.

- Un run MLflow par exécution : paramètres, métriques de validation, de test et
  de backtest, fichiers de métriques en artefacts.
- Le conseiller retenu est enregistré au format skops (jamais pickle) et inscrit
  au registre sous le nom `conseiller`.
- `models/version.json` garde le numéro de version du registre : l'API le renvoie
  dans chaque réponse. La promotion (alias) se fera avec Prefect (étape 4).
"""
import json

import mlflow
import mlflow.sklearn
import skops.io as sio

from src.modeles import DOSSIER, charger_modele, charger_regles
from src.parametres import RACINE, lire_parametres

METRIQUES = RACINE / "metriques"


def lire_json(nom):
    return json.loads((METRIQUES / nom).read_text(encoding="utf-8"))


def metriques_a_plat(validation, evaluation, backtest, retenu):
    """Valeurs numériques utiles, avec un préfixe par période."""
    jugement = validation["baseline"] if retenu == "baseline" else next(
        c for c in validation["candidats_flaml"] if c["modele"] == retenu
    )
    m = {"validation_f1_macro_regle": jugement["f1_macro_regle"]}
    m.update({f"validation_backtest_{k}": v for k, v in jugement["backtest"].items()})
    m.update({f"test_{k}": v for k, v in evaluation["conseiller"].items() if isinstance(v, (int, float))})
    m.update({f"test_backtest_{k}": v for k, v in backtest["conseiller"].items()})
    m.update({f"test_acheter_et_garder_{k}": v for k, v in backtest["acheter_et_garder"].items()})
    return m


if __name__ == "__main__":
    p = lire_parametres()
    regles = charger_regles()
    modele = charger_modele("conseiller")
    retenu = regles["conseiller"]["modele"]

    mlflow.set_tracking_uri(p["mlflow"]["tracking_uri"])
    mlflow.set_experiment(p["mlflow"]["experience"])
    with mlflow.start_run(run_name=f"conseiller_{retenu}"):
        mlflow.log_params({
            "modele_retenu": retenu,
            "seuil_confiance": regles["conseiller"]["seuil"],
            "horizon": p["horizon"],
            "seuil": p["seuil"],
            "purge": p["purge"],
            "frais": p["frais"],
            "marge_validation": p["marge_validation"],
            "graine": p["graine"],
            "debut_validation": p["decoupage"]["debut_validation"],
            "debut_test": p["decoupage"]["debut_test"],
        })
        mlflow.log_metrics(metriques_a_plat(
            lire_json("validation.json"), lire_json("evaluation.json"), lire_json("backtest.json"), retenu
        ))
        for nom in ("validation.json", "evaluation.json", "backtest.json"):
            mlflow.log_artifact(str(METRIQUES / nom), artifact_path="metriques")
        mlflow.log_dict(regles, "regles.json")
        info = mlflow.sklearn.log_model(
            modele,
            name="conseiller",
            serialization_format=mlflow.sklearn.SERIALIZATION_FORMAT_SKOPS,
            skops_trusted_types=sio.get_untrusted_types(data=sio.dumps(modele)),
            registered_model_name="conseiller",
        )

    version = {"conseiller": str(info.registered_model_version)}
    (DOSSIER / "version.json").write_text(json.dumps(version, indent=2), encoding="utf-8")
    print(f"Conseiller ({retenu}) enregistré dans MLflow : version {version['conseiller']}")
