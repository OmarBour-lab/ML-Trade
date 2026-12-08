"""Règle de validation relue par Prefect : un modèle moins bon est refusé."""
import json

import pandas as pd
import pytest
from sklearn.dummy import DummyClassifier

from src.parametres import RACINE, lire_parametres
from src.validation import valider_conseiller, valider_generateur

P = lire_parametres()
MARGE = P["marge_validation"]
BASE = {"modele": "baseline", "f1_macro_regle": 0.30, "sharpe_backtest": 1.0}


def metriques(f1, sharpe, retenu="flaml_lgbm"):
    return {"modele_retenu": retenu, "baseline": BASE,
            "candidats_flaml": [{"modele": "flaml_lgbm", "f1_macro_regle": f1, "sharpe_backtest": sharpe}]}


@pytest.mark.parametrize("f1, sharpe, accepte", [
    (0.25, 1.5, False),           # F1 moins bon
    (0.31, 1.5, False),           # meilleur, mais sous la marge
    (0.30 + MARGE, 0.9, False),   # F1 suffisant, Sharpe plus faible
    (0.30 + MARGE, 1.0, True),    # bat la baseline sur les deux critères
])
def test_regle_du_conseiller(f1, sharpe, accepte):
    assert valider_conseiller(metriques(f1, sharpe), MARGE)[0] is accepte


def test_baseline_retenue_acceptee():
    assert valider_conseiller(metriques(0.1, 0.0, retenu="baseline"), MARGE)[0]


def test_regle_du_generateur():
    def g(score_g, score_b, retenu="generateur"):
        return {"retenu": retenu, "validation": {"generateur": {"resume": {"score": score_g}},
                                                 "bootstrap": {"resume": {"score": score_b}}}}
    assert valider_generateur(g(0.3, 0.9))[0]
    assert not valider_generateur(g(0.95, 0.9))[0]
    assert valider_generateur(g(0.95, 0.9, retenu="bootstrap"))[0]


FEATURES = RACINE / "data" / "features"


@pytest.mark.skipif(not (FEATURES / "validation.parquet").exists(), reason="données DVC absentes (CI)")
def test_conseiller_volontairement_moins_bon_refuse_sur_donnees_reelles():
    """Un conseiller qui dit toujours « conserver », jugé comme un candidat FLAML sur 2023."""
    from src.backtest import lire_prix
    from src.entrainer_conseiller import juger
    from src.modeles import colonnes_variables

    validation = pd.read_parquet(FEATURES / "validation.parquet")
    reel = json.loads((RACINE / "metriques" / "validation.json").read_text(encoding="utf-8"))
    frequences = json.loads((RACINE / "models" / "conseiller.json").read_text(encoding="utf-8"))["frequences"]
    X = validation[colonnes_variables(validation)]
    constant = DummyClassifier(strategy="constant", constant=1).fit(X, validation["etiquette"])
    jugement = juger("flaml_lgbm", constant, validation, lire_prix(), frequences, P)

    candidat = dict(reel, modele_retenu="flaml_lgbm", candidats_flaml=[jugement])
    accepte, raison = valider_conseiller(candidat, MARGE)
    print(raison)
    assert not accepte
    assert jugement["f1_macro_regle"] < reel["baseline"]["f1_macro_regle"]
    # le conseiller réellement en service passe la règle
    assert valider_conseiller(reel, MARGE)[0]
