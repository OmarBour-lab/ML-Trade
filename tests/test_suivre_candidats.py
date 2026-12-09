"""Étape `suivre_candidats` : runs des candidats dans une base MLflow temporaire."""
import pytest
from mlflow.tracking import MlflowClient

from src.suivre_candidats import candidats_conseiller, candidats_generateur, suivre

VALIDATION = {
    "modele_retenu": "baseline",
    "raison": "le meilleur candidat FLAML ne bat pas la baseline",
    "baseline": {"modele": "baseline", "seuil": 0.04, "f1_macro_regle": 0.31,
                 "backtest": {"sharpe": 1.3, "rendement_total": 0.15}},
    "candidats_flaml": [
        {"modele": "flaml_lgbm", "seuil": 0.0, "f1_macro_regle": 0.28,
         "backtest": {"sharpe": 1.2, "rendement_total": 0.14},
         "recherche": {"configuration": {"n_estimators": 4}}},
        {"modele": "flaml_xgboost", "seuil": 0.0, "f1_macro_regle": 0.25,
         "backtest": {"sharpe": 1.0, "rendement_total": 0.06},
         "recherche": {"configuration": {"n_estimators": 4}}},
    ],
}
GENERATEUR = {
    "retenu": "generateur",
    "raison": "score de réalisme",
    "validation": {"generateur": {"resume": {"score": 0.34}}, "bootstrap": {"resume": {"score": 0.95}}},
    "test": {"generateur": {"resume": {"score": 0.44}}, "bootstrap": {"resume": {"score": 0.88}}},
}


@pytest.fixture
def client(tmp_path):
    c = MlflowClient(tracking_uri=f"sqlite:///{(tmp_path / 'mlflow.db').as_posix()}")
    experience_id = c.create_experiment("conseiller", artifact_location=(tmp_path / "art").as_uri())
    run = c.create_run(experience_id, run_name="conseiller_baseline")
    c.set_terminated(run.info.run_id)
    c.create_registered_model("conseiller")
    c.create_model_version("conseiller", f"runs:/{run.info.run_id}/conseiller", run_id=run.info.run_id)
    c.set_registered_model_alias("conseiller", "champion", "1")
    return c


def runs(client):
    experience_id = client.get_experiment_by_name("conseiller").experiment_id
    return {r.info.run_name: r for r in client.search_runs([experience_id])}


def test_candidats_refuses_et_retenu_tague(client):
    crees = suivre(client, "conseiller", "conseiller", "1", "baseline",
                   candidats_conseiller(VALIDATION), VALIDATION["raison"])
    assert crees == ["flaml_lgbm", "flaml_xgboost"]
    r = runs(client)
    assert r["candidat_flaml_lgbm"].data.tags["statut"] == "refusé"
    assert r["candidat_flaml_lgbm"].data.metrics["validation_f1_macro_regle"] == 0.28
    assert r["candidat_flaml_lgbm"].data.params["flaml_n_estimators"] == "4"
    retenu = r["conseiller_baseline"]
    assert retenu.data.tags["statut"] == "retenu"
    assert retenu.data.tags["registre"] == "conseiller version 1 (alias : champion)"
    # mêmes noms de métriques que les candidats : mêmes colonnes dans MLflow
    assert retenu.data.metrics["validation_backtest_sharpe"] == 1.3
    # même date que le run retenu, avec la trace du jour d'ajout
    assert r["candidat_flaml_lgbm"].info.start_time == retenu.info.start_time
    assert "suivi_ajoute_le" in r["candidat_flaml_lgbm"].data.tags


def test_relancer_ne_cree_rien_et_registre_inchange(client):
    candidats = candidats_conseiller(VALIDATION)
    suivre(client, "conseiller", "conseiller", "1", "baseline", candidats, "r")
    assert suivre(client, "conseiller", "conseiller", "1", "baseline", candidats, "r") == []
    assert len(runs(client)) == 3
    assert len(client.search_model_versions("name = 'conseiller'")) == 1


def test_candidats_generateur_metriques_par_periode():
    c = candidats_generateur(GENERATEUR)
    assert set(c) == {"generateur", "bootstrap"}
    assert c["bootstrap"][0] == {"validation_score": 0.95, "test_score": 0.88}
