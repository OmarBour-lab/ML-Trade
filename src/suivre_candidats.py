"""Étape DVC `suivre_candidats` : la comparaison des candidats visible dans MLflow.

- Un run MLflow par candidat refusé (FLAML pour le conseiller, bootstrap pour le
  générateur), avec ses métriques de validation sous les mêmes noms que le modèle
  retenu : l'interface MLflow les affiche dans les mêmes colonnes.
- Le run du modèle inscrit au registre reçoit le tag `statut = retenu` et le numéro
  de version du registre.
- Les runs des candidats portent la date du run retenu (même exécution du pipeline) ;
  le tag `suivi_ajoute_le` garde le jour où ils ont été ajoutés à MLflow.
- Ne réentraîne rien et ne touche pas au registre (aucune nouvelle version).
  Les valeurs viennent de `metriques/validation.json` et `metriques/generateur.json`.
- Relancer l'étape ne crée pas de doublon : un run de candidat déjà présent est gardé.
"""
import json
from datetime import date

import mlflow
from mlflow.tracking import MlflowClient

from src.modeles import DOSSIER
from src.parametres import RACINE, lire_parametres

METRIQUES = RACINE / "metriques"


def candidats_conseiller(validation):
    """{nom: (métriques, paramètres)} pour la baseline et chaque candidat FLAML."""
    resultat = {}
    for c in [validation["baseline"], *validation["candidats_flaml"]]:
        metriques = {"validation_f1_macro_regle": c["f1_macro_regle"]}
        metriques.update({f"validation_backtest_{k}": v for k, v in c["backtest"].items()})
        parametres = {"modele": c["modele"], "seuil_confiance": c["seuil"]}
        configuration = c.get("recherche", {}).get("configuration", {})
        parametres.update({f"flaml_{k}": v for k, v in configuration.items()})
        resultat[c["modele"]] = (metriques, parametres)
    return resultat


def candidats_generateur(generateur):
    """{nom: (métriques, paramètres)} pour chaque modèle comparé en réalisme."""
    return {
        nom: (
            {f"{periode}_{k}": v for periode in ("validation", "test")
             for k, v in generateur[periode][nom]["resume"].items()},
            {"modele": nom},
        )
        for nom in generateur["validation"]
    }


def run_existant(client, experience_id, nom):
    runs = client.search_runs([experience_id], filter_string=f"tags.candidat = '{nom}'")
    return runs[0] if runs else None


def suivre(client, experience, nom_registre, version, retenu, candidats, raison):
    """Tague le run inscrit au registre et crée un run par candidat refusé.

    Renvoie la liste des runs créés (vide si tout existait déjà)."""
    experience_id = client.get_experiment_by_name(experience).experiment_id
    modele = client.get_model_version(nom_registre, version)
    alias = ", ".join(modele.aliases) or "aucun"
    run_retenu = client.get_run(modele.run_id)
    client.set_tag(run_retenu.info.run_id, "statut", "retenu")
    client.set_tag(run_retenu.info.run_id, "registre", f"{nom_registre} version {version} (alias : {alias})")
    for k, v in candidats[retenu][0].items():
        if k not in run_retenu.data.metrics:
            client.log_metric(run_retenu.info.run_id, k, v)

    crees = []
    for nom, (metriques, parametres) in candidats.items():
        if nom == retenu or run_existant(client, experience_id, nom):
            continue
        # Même date que le run retenu : les résultats viennent de la même exécution du pipeline.
        debut, fin = run_retenu.info.start_time, run_retenu.info.end_time or run_retenu.info.start_time
        run = client.create_run(experience_id, start_time=debut, run_name=f"candidat_{nom}", tags={
            "candidat": nom, "statut": "refusé", "raison": raison,
            "suivi_ajoute_le": date.today().isoformat(),
        })
        for k, v in parametres.items():
            client.log_param(run.info.run_id, k, v)
        for k, v in metriques.items():
            client.log_metric(run.info.run_id, k, v, timestamp=debut)
        client.set_terminated(run.info.run_id, end_time=fin)
        crees.append(nom)
    return crees


def lire_json(chemin):
    return json.loads(chemin.read_text(encoding="utf-8"))


if __name__ == "__main__":
    p = lire_parametres()
    mlflow.set_tracking_uri(p["mlflow"]["tracking_uri"])
    client = MlflowClient()

    validation = lire_json(METRIQUES / "validation.json")
    crees = suivre(
        client, p["mlflow"]["experience"], "conseiller",
        lire_json(DOSSIER / "version.json")["conseiller"],
        validation["modele_retenu"], candidats_conseiller(validation), validation["raison"],
    )
    print(f"Conseiller : runs de candidats créés {crees or 'aucun (déjà présents)'}")

    generateur = lire_json(METRIQUES / "generateur.json")
    crees = suivre(
        client, p["generateur"]["experience_mlflow"], "generateur",
        lire_json(DOSSIER / "version_generateur.json")["generateur"],
        generateur["retenu"], candidats_generateur(generateur), generateur["raison"],
    )
    print(f"Générateur : runs de candidats créés {crees or 'aucun (déjà présents)'}")
