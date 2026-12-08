"""Références naïves de l'étape `comparer` (données synthétiques : sans les données DVC)."""
import numpy as np
import pytest

from src.backtest import backtester
from src.comparer import MarcheAleatoire, noter, references_conseiller
from src.features import construire_jeu
from src.generateur import simuler
from src.modeles import colonnes_variables
from src.parametres import lire_parametres
from src.regle import avis

P = lire_parametres()
FREQUENCES = [0.25, 0.5, 0.25]


@pytest.fixture(scope="module")
def jeu(prix_synthetiques):
    return construire_jeu(prix_synthetiques, P)


@pytest.fixture(scope="module")
def references(jeu):
    return references_conseiller(jeu[colonnes_variables(jeu)], jeu["etiquette"], P["graine"])


def test_toujours_conserver_ne_fait_rien(jeu, references, prix_synthetiques):
    m = references["toujours_conserver"]
    voyants = avis(m.predict_proba(jeu[colonnes_variables(jeu)]), FREQUENCES, 0.04)
    assert (voyants == 1).all()
    mesures, valeur = backtester(jeu, prix_synthetiques, m, FREQUENCES, 0.04, P)
    assert mesures["nombre_operations"] == 0 and mesures["rendement_total"] == 0
    assert (valeur == 1).all()


def test_hasard_reproductible_et_varie(jeu, references, prix_synthetiques):
    X = jeu[colonnes_variables(jeu)]
    m = references["hasard_frequences"]
    a, b = m.predict_proba(X), m.predict_proba(X)
    assert np.array_equal(a, b)  # graine fixe
    assert set(avis(a, FREQUENCES, 0.04)) == {0, 1, 2}  # les trois voyants apparaissent
    notes = noter(jeu, prix_synthetiques, m, FREQUENCES, 0.04, P)
    assert 0 <= notes["f1_macro_regle"] <= 1 and notes["taux_pas_d_avis"] == 0


def test_marche_aleatoire_moyenne_et_correlations():
    rng = np.random.default_rng(0)
    cov = np.array([[1.0, 0.6], [0.6, 2.0]]) * 1e-4
    r = rng.multivariate_normal([0.001, -0.002], cov, size=20000)
    m = MarcheAleatoire().fit(r)
    tirages = np.vstack([m.tirer(np.ones((1, 1, 2)), [7], j) for j in range(20000)])
    assert np.allclose(tirages.mean(axis=0), [0.001, -0.002], atol=3e-4)
    assert np.allclose(np.cov(tirages.T), cov, rtol=0.1)


def test_marche_aleatoire_reproductible(rendements_synthetiques):
    m = MarcheAleatoire().fit(rendements_synthetiques)
    depart = np.full((2, 1, rendements_synthetiques.shape[1]), 100.0)
    a = simuler(m, depart, [42, 43], 0, 10)
    assert a.shape == (2, 10, rendements_synthetiques.shape[1])
    assert np.array_equal(a, simuler(m, depart, [42, 43], 0, 10))  # même graine -> mêmes prix
    assert not np.array_equal(a[0], a[1])  # graines différentes -> prix différents
    # 5 jours d'un coup = 5 appels d'un jour
    p = depart
    for j in range(5):
        p = np.concatenate([p, simuler(m, p, [42, 43], j, 1)], axis=1)
    assert np.allclose(p[:, 1:], a[:, :5])
