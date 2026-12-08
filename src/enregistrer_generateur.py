"""Étape DVC `enregistrer_generateur` : suivi MLflow et registre du modèle `generateur`.

Le modèle retenu par `evaluer_generateur` (générateur à quantiles, ou bootstrap par
blocs s'il est refusé) est enregistré au format skops et inscrit au registre sous le
nom `generateur`. `models/version_generateur.json` garde le numéro de version, renvoyé
par l'API. Étape séparée de `enregistrer` pour ne pas créer de nouvelle version du conseiller.
"""
import json

import mlflow
import mlflow.sklearn
import skops.io as sio

from src.modeles import DOSSIER, charger_modele
from src.parametres import RACINE, lire_parametres

if __name__ == "__main__":
    p = lire_parametres()
    g = p["generateur"]
    metriques = json.loads((RACINE / "metriques" / "generateur.json").read_text(encoding="utf-8"))
    retenu = metriques["retenu"]
    modele = charger_modele(retenu)

    mlflow.set_tracking_uri(p["mlflow"]["tracking_uri"])
    mlflow.set_experiment(g["experience_mlflow"])
    with mlflow.start_run(run_name=f"generateur_{retenu}"):
        mlflow.log_params({
            "modele_retenu": retenu,
            "quantiles": str(p["quantiles"]),
            "retards": g["retards"],
            "fenetres_volatilite": str(g["fenetres_volatilite"]),
            **{f"lightgbm_{k}": v for k, v in g["lightgbm"].items()},
            "longueur_bloc": g["longueur_bloc"],
            "trajectoires": g["trajectoires"],
            "horizon_simulation": g["horizon_simulation"],
            "graine": p["graine"],
            "debut_validation": p["decoupage"]["debut_validation"],
            "debut_test": p["decoupage"]["debut_test"],
        })
        mlflow.log_metrics({
            f"{periode}_{nom}_{k}": v
            for periode in ("validation", "test")
            for nom in ("generateur", "bootstrap")
            for k, v in metriques[periode][nom]["resume"].items()
        })
        mlflow.log_artifact(str(RACINE / "metriques" / "generateur.json"), artifact_path="metriques")
        info = mlflow.sklearn.log_model(
            modele,
            name="generateur",
            serialization_format=mlflow.sklearn.SERIALIZATION_FORMAT_SKOPS,
            skops_trusted_types=sio.get_untrusted_types(data=sio.dumps(modele)),
            registered_model_name="generateur",
        )

    version = {"generateur": str(info.registered_model_version)}
    (DOSSIER / "version_generateur.json").write_text(json.dumps(version, indent=2), encoding="utf-8")
    print(f"Générateur ({retenu}) enregistré dans MLflow : version {version['generateur']}")
