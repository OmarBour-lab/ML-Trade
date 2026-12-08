"""Flux Prefect hebdomadaire : collecte → dérive → `dvc repro` → règle de validation → promotion MLflow.

- Collecte : `collecter` est gelée dans dvc.yaml (l'instantané ne change pas par accident) ;
  le flux la dégèle, la relance, la regèle (même en cas d'échec) puis pousse l'instantané
  dans le remote DVC.
- Avant `dvc repro`, `models/` est copié dans `sauvegardes/<horodatage>/`.
- Règle de validation (src/validation.py) : si elle passe, l'alias MLflow `champion` est
  posé sur la nouvelle version ; sinon les anciens fichiers du modèle sont remis dans
  `models/`, l'alias ne bouge pas, et le refus est signalé (journal Prefect + résumé JSON).
- Le flux ne fait aucun commit git : `dvc.lock` est à commiter à la main.

Lancement depuis la racine du projet (serveur Prefect démarré : `prefect server start`) :
- une fois :            python -m flux.hebdomadaire
- sans collecte :       python -m flux.hebdomadaire --sans-collecte   (Yahoo indisponible)
- planifié (samedi) :   python -m flux.hebdomadaire --servir
"""
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from prefect import flow, task

from src.derive import produire_rapport
from src.parametres import RACINE, lire_parametres
from src.validation import valider_conseiller, valider_generateur

# fichiers de models/ propres à chaque modèle (remis en place ensemble en cas de refus)
FICHIERS = {
    "conseiller": ["conseiller.skops", "conseiller.json", "baseline.skops", "version.json"],
    "generateur": ["generateur.skops", "bootstrap.skops", "generateur.json", "version_generateur.json"],
}
VERSIONS = {"conseiller": "version.json", "generateur": "version_generateur.json"}


def lancer(commande, racine):
    """Commande DVC avec le Python du venv (les étapes DVC lancent `python -m ...`)."""
    print("$ dvc " + " ".join(commande))
    env = dict(os.environ, PATH=str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"])
    subprocess.run([sys.executable, "-m", "dvc", *commande], cwd=racine, env=env, check=True)


@task
def collecter(racine):
    lancer(["unfreeze", "collecter"], racine)
    try:
        lancer(["repro", "collecter"], racine)
    finally:
        lancer(["freeze", "collecter"], racine)
    lancer(["push", "collecter"], racine)  # instantané des données dans le remote DVC


@task
def derive(racine):
    return produire_rapport(racine)


@task
def sauvegarder(racine, cible):
    shutil.copytree(racine / "models", cible, ignore=shutil.ignore_patterns(".gitignore"))
    return cible


@task
def reproduire(racine):
    lancer(["repro"], racine)
    lancer(["push"], racine)


@task
def valider(racine, marge):
    def lire(nom):
        return json.loads((racine / "metriques" / nom).read_text(encoding="utf-8"))

    return {
        "conseiller": dict(zip(("accepte", "raison"), valider_conseiller(lire("validation.json"), marge))),
        "generateur": dict(zip(("accepte", "raison"), valider_generateur(lire("generateur.json")))),
    }


@task
def promouvoir(racine, modele, tracking_uri, alias):
    from mlflow import MlflowClient

    version = json.loads((racine / "models" / VERSIONS[modele]).read_text(encoding="utf-8"))[modele]
    MlflowClient(tracking_uri=tracking_uri).set_registered_model_alias(modele, alias, version)
    return version


@task
def restaurer(racine, sauvegarde, modele):
    for nom in FICHIERS[modele]:
        shutil.copy2(sauvegarde / nom, racine / "models" / nom)


@flow(name="mise_a_jour_hebdomadaire", log_prints=True)
def hebdomadaire(racine: Path = RACINE, collecte: bool = True):
    p = lire_parametres(racine / "params.yaml")
    o = p["orchestration"]
    horodatage = datetime.now().strftime("%Y-%m-%d_%H%M%S")

    if collecte:
        collecter(racine)
    else:
        print("Collecte sautée (--sans-collecte) : instantané DVC actuel.")
    resume_derive = derive(racine)
    sauvegarde = sauvegarder(racine, racine / o["sauvegardes"] / horodatage)
    reproduire(racine)
    decisions = valider(racine, p["marge_validation"])

    for modele, d in decisions.items():
        if d["accepte"]:
            d["version_promue"] = promouvoir(racine, modele, p["mlflow"]["tracking_uri"], o["alias"])
            print(f"{modele} accepté, version {d['version_promue']} promue « {o['alias']} » : {d['raison']}")
        else:
            restaurer(racine, sauvegarde, modele)
            print(f"ATTENTION : nouveau {modele} REFUSÉ ({d['raison']}) : anciens fichiers remis dans models/, "
                  f"alias « {o['alias']} » inchangé.")

    resume = {
        "horodatage": horodatage,
        "derive": [{k: c.get(k) for k in ("comparaison", "statut", "part_colonnes_en_derive")}
                   for c in resume_derive["comparaisons"]],
        "decisions": decisions,
        "sauvegarde": str(sauvegarde),
    }
    dossier = racine / p["surveillance"]["rapports"]
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / f"flux_{horodatage}.json").write_text(json.dumps(resume, indent=2, ensure_ascii=False),
                                                     encoding="utf-8")
    return resume


if __name__ == "__main__":
    if "--servir" in sys.argv:
        from prefect.schedules import Cron

        o = lire_parametres()["orchestration"]
        hebdomadaire.serve(name="hebdomadaire", schedules=[Cron(o["cron"], timezone=o["fuseau"])])
    else:
        hebdomadaire(collecte="--sans-collecte" not in sys.argv)
