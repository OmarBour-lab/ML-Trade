"""Mesures de réalisme : valeurs connues sur des séries simples."""
import numpy as np
import pytest

from src.realisme import acf_abs, mesurer


def test_acf_abs_nulle_sans_memoire_et_forte_avec_regimes():
    rng = np.random.default_rng(0)
    assert abs(acf_abs(rng.normal(size=20000), 10)) < 0.02
    regimes = rng.normal(size=20000) * np.where(np.arange(20000) // 100 % 2 == 0, 0.5, 3.0)
    assert acf_abs(regimes, 10) > 0.3


def test_series_identiques_au_reel_donnent_un_score_presque_nul():
    rng = np.random.default_rng(1)
    reels = rng.standard_t(5, size=(5000, 2)) * 0.01
    simules = np.repeat(reels[None], 3, axis=0)
    m = mesurer(simules, reels, ["a", "b"], 5, 252)
    assert m["resume"]["ks"] == 0
    assert m["resume"]["ecart_kurtosis"] == pytest.approx(0, abs=1e-9)
    assert m["resume"]["ecart_acf_abs"] == pytest.approx(0, abs=1e-9)
    # volatilité des deux moitiés proche de celle du tout
    assert m["resume"]["ecart_volatilite"] < 0.05


def test_loi_normale_kurtosis_3_et_volatilite_mal_calibree_penalisee():
    rng = np.random.default_rng(2)
    reels = rng.normal(0, 0.01, size=(5000, 1))
    bonne = mesurer(rng.normal(0, 0.01, size=(50, 252, 1)), reels, ["a"], 5, 252)
    trop_volatile = mesurer(rng.normal(0, 0.03, size=(50, 252, 1)), reels, ["a"], 5, 252)
    assert bonne["par_serie"]["a"]["kurtosis_reelle"] == pytest.approx(3, abs=0.2)
    assert bonne["resume"]["score"] < trop_volatile["resume"]["score"]
    assert trop_volatile["par_serie"]["a"]["ecart_volatilite"] == pytest.approx(2, abs=0.2)
