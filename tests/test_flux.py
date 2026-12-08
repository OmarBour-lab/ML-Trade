"""Flux hebdomadaire sans DVC ni serveur Prefect : commandes et MLflow simulés."""
import json
import shutil

import pytest

import flux.hebdomadaire as flux
from src.parametres import RACINE

TACHES = ("collecter", "derive", "sauvegarder", "reproduire", "valider", "promouvoir", "restaurer")
TOUS = [n for noms in flux.FICHIERS.values() for n in noms]


def metriques_validation(f1_flaml):
    base = {"modele": "baseline", "f1_macro_regle": 0.30, "sharpe_backtest": 1.0}
    return {"modele_retenu": "flaml_lgbm", "baseline": base,
            "candidats_flaml": [{"modele": "flaml_lgbm", "f1_macro_regle": f1_flaml, "sharpe_backtest": 1.2}]}


METRIQUES_GENERATEUR = {"retenu": "generateur", "validation": {
    "generateur": {"resume": {"score": 0.3}}, "bootstrap": {"resume": {"score": 0.9}}}}


@pytest.fixture
def projet(tmp_path, monkeypatch):
    """Faux projet : anciens modèles ; `dvc repro` écrit de nouveaux modèles et leurs métriques."""
    shutil.copy(RACINE / "params.yaml", tmp_path / "params.yaml")
    (tmp_path / "models").mkdir()
    (tmp_path / "metriques").mkdir()
    for nom in TOUS:
        (tmp_path / "models" / nom).write_text("ancien", encoding="utf-8")
    etat = {"commandes": [], "promus": [], "f1_flaml": 0.25, "echec": None}

    def lancer(commande, racine):
        etat["commandes"].append(" ".join(commande))
        if commande == etat["echec"]:
            raise RuntimeError("échec simulé")
        if commande == ["repro"]:
            for nom in TOUS:
                (racine / "models" / nom).write_text("nouveau", encoding="utf-8")
            (racine / "metriques" / "validation.json").write_text(
                json.dumps(metriques_validation(etat["f1_flaml"])), encoding="utf-8")
            (racine / "metriques" / "generateur.json").write_text(json.dumps(METRIQUES_GENERATEUR), encoding="utf-8")

    for nom in TACHES:  # fonctions seules, hors du moteur Prefect
        monkeypatch.setattr(flux, nom, getattr(flux, nom).fn)
    monkeypatch.setattr(flux, "lancer", lancer)
    monkeypatch.setattr(flux, "derive", lambda racine: {"comparaisons": []})
    monkeypatch.setattr(flux, "promouvoir", lambda racine, modele, uri, alias: etat["promus"].append(modele) or "2")
    return tmp_path, etat


def contenu(racine, nom):
    return (racine / "models" / nom).read_text(encoding="utf-8")


def test_conseiller_moins_bon_refuse_et_anciens_modeles_remis(projet):
    racine, etat = projet
    resume = flux.hebdomadaire.fn(racine=racine)
    assert resume["decisions"]["conseiller"]["accepte"] is False
    assert resume["decisions"]["generateur"]["accepte"] is True
    assert etat["promus"] == ["generateur"]  # l'alias du conseiller ne bouge pas
    assert all(contenu(racine, n) == "ancien" for n in flux.FICHIERS["conseiller"])
    assert all(contenu(racine, n) == "nouveau" for n in flux.FICHIERS["generateur"])
    assert len(list((racine / "rapports").glob("flux_*.json"))) == 1


def test_conseiller_meilleur_promu(projet):
    racine, etat = projet
    etat["f1_flaml"] = 0.40
    resume = flux.hebdomadaire.fn(racine=racine)
    assert etat["promus"] == ["conseiller", "generateur"]
    assert resume["decisions"]["conseiller"]["version_promue"] == "2"
    assert all(contenu(racine, n) == "nouveau" for n in TOUS)


def test_ordre_des_commandes(projet):
    racine, etat = projet
    flux.hebdomadaire.fn(racine=racine)
    assert etat["commandes"] == ["unfreeze collecter", "repro collecter", "freeze collecter",
                                 "push collecter", "repro", "push"]


def test_sans_collecte(projet):
    racine, etat = projet
    flux.hebdomadaire.fn(racine=racine, collecte=False)
    assert etat["commandes"] == ["repro", "push"]


def test_collecte_regelee_meme_en_cas_d_echec(projet):
    racine, etat = projet
    etat["echec"] = ["repro", "collecter"]
    with pytest.raises(RuntimeError):
        flux.hebdomadaire.fn(racine=racine)
    assert etat["commandes"] == ["unfreeze collecter", "repro collecter", "freeze collecter"]
    assert all(contenu(racine, n) == "ancien" for n in TOUS)
