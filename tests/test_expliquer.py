import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier

from src.expliquer import contributions, decrire, modele_sous_calibration, raisons
from tests.conftest import calibre


def test_shap_lineaire_exact(modele_lineaire, jeu_synthetique):
    """Sur la régression logistique, SHAP = coefficient x valeur normalisée."""
    X = jeu_synthetique[0].head(20)
    pipeline = modele_sous_calibration(modele_lineaire)
    Z = pipeline[:-1].transform(X)
    attendu = Z[:, :, None] * pipeline[-1].coef_.T[None, :, :]
    valeurs = contributions(modele_lineaire, X)
    assert valeurs.shape == (20, X.shape[1], 3)
    np.testing.assert_allclose(valeurs, attendu, atol=1e-10)


def test_shap_deterministe(modele_lineaire, jeu_synthetique):
    X = jeu_synthetique[0].head(5)
    assert np.array_equal(contributions(modele_lineaire, X), contributions(modele_lineaire, X))


def test_shap_arbres(jeu_synthetique):
    """Un conseiller FLAML (LightGBM) retenu plus tard reste explicable."""
    X, y = jeu_synthetique
    modele = calibre(LGBMClassifier(n_estimators=5, verbose=-1, random_state=0), X, y)
    valeurs = contributions(modele, X.head(5))
    assert valeurs.shape == (5, X.shape[1], 3)
    assert np.array_equal(valeurs, contributions(modele, X.head(5)))


def test_phrases_en_francais():
    assert decrire("rendement_5j", 0.0234) == "l'action a varié de +2,3 % sur 5 jour(s)"
    assert decrire("rsi", 71.6) == "le RSI (force relative) est à 72 sur 100"
    assert decrire("beta", 1.234) == "le bêta face à l'indice est de 1,23"


def test_raisons_vers_la_classe_affichee():
    ligne = pd.Series({"rsi": 80.0, "beta": 1.1, "rendement_5j": -0.03})
    shap = np.array([[0.5, -0.1, -0.4], [-0.2, 0.0, 0.2], [0.1, 0.0, -0.1]])  # (variables, classes)
    r = raisons(shap, ligne, classe=0, nb=3)
    # seules les variables qui poussent vers « vendre » (contribution > 0), de la plus forte à la plus faible
    assert r == [
        "Le RSI (force relative) est à 80 sur 100, ce qui pousse vers « vendre ».",
        "L'action a varié de -3,0 % sur 5 jour(s), ce qui pousse vers « vendre ».",
    ]
