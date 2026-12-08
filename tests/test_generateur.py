"""Générateur à quantiles et bootstrap par blocs : tirage, reproductibilité, bêta."""
import numpy as np
import pandas as pd
import pytest
import skops.io as sio

from src.generateur import BootstrapBlocs, Generateur, simuler, tirer_quantiles, variables
from src.parametres import lire_parametres

P = lire_parametres()
NIVEAUX = np.array(P["quantiles"])
Q = np.array([[-3.0, -2.0, -1.0, 0.0, 1.0, 2.0, 3.0]])


def depart(prix_synthetiques, n=1):
    """Historiques de départ (n, T, séries), indice en colonne 0."""
    prix = prix_synthetiques[[P["indice"]] + P["actions"]].to_numpy()
    return np.repeat(prix[None], n, axis=0)


def test_variables_identiques_au_calcul_pandas():
    x = np.random.default_rng(1).normal(size=200)
    v = variables(x, 3, [5, 20])
    s = pd.Series(x)
    attendu = [x[-1], x[-2], x[-3], s.rolling(5).std().iloc[-1], s.rolling(20).std().iloc[-1]]
    np.testing.assert_allclose(v, attendu)


def test_tirage_exact_aux_quantiles_et_croissant():
    u = np.concatenate([NIVEAUX, np.linspace(0.001, 0.999, 500)])
    x = tirer_quantiles(np.repeat(Q, len(u), axis=0), NIVEAUX, u)
    np.testing.assert_allclose(x[:len(NIVEAUX)], Q[0])
    ordre = np.argsort(u)
    assert np.all(np.diff(x[ordre]) >= 0)


def test_queues_exponentielles_au_dela_des_quantiles_extremes():
    """Au-delà de 5 % et 95 %, les valeurs dépassent les quantiles extrêmes, sans saut."""
    u = np.array([0.0001, 0.01, 0.05 - 1e-9, 0.95 + 1e-9, 0.99, 0.9999])
    x = tirer_quantiles(np.repeat(Q, len(u), axis=0), NIVEAUX, u)
    assert x[0] < x[1] < -3 and 3 < x[4] < x[5]
    assert x[2] == pytest.approx(-3) and x[3] == pytest.approx(3)


def test_quantiles_croises_remis_en_ordre():
    x = tirer_quantiles(Q[:, ::-1].copy(), NIVEAUX, np.array([0.5]))
    assert x[0] == pytest.approx(0)


def test_meme_graine_memes_prix(generateur_synthetique, prix_synthetiques):
    d = depart(prix_synthetiques)
    a = simuler(generateur_synthetique, d, [42], 0, 5)
    b = simuler(generateur_synthetique, d, [42], 0, 5)
    c = simuler(generateur_synthetique, d, [43], 0, 5)
    np.testing.assert_array_equal(a, b)
    assert not np.array_equal(a, c)
    assert a.shape == (1, 5, 1 + len(P["actions"])) and np.all(a > 0)


@pytest.mark.parametrize("modele", ["generateur", "bootstrap"])
def test_cinq_jours_d_un_coup_egal_cinq_fois_un_jour(modele, generateur_synthetique, rendements_synthetiques,
                                                    prix_synthetiques):
    m = generateur_synthetique if modele == "generateur" else BootstrapBlocs(3).fit(rendements_synthetiques)
    d = depart(prix_synthetiques)
    d_un_coup = simuler(m, d, [7], 10, 5)
    pas_a_pas = d
    for jour in range(10, 15):
        pas_a_pas = np.concatenate([pas_a_pas, simuler(m, pas_a_pas, [7], jour, 1)], axis=1)
    np.testing.assert_array_equal(d_un_coup[0], pas_a_pas[0, -5:])


def test_relecture_skops_meme_simulation(generateur_synthetique, prix_synthetiques):
    relu = sio.loads(sio.dumps(generateur_synthetique),
                     trusted=sio.get_untrusted_types(data=sio.dumps(generateur_synthetique)))
    d = depart(prix_synthetiques)
    np.testing.assert_array_equal(simuler(relu, d, [1], 0, 3), simuler(generateur_synthetique, d, [1], 0, 3))


def test_beta_retrouve():
    """Sur des données construites avec r_action = 1,5 × r_indice + bruit, le bêta estimé ≈ 1,5."""
    rng = np.random.default_rng(3)
    indice = rng.normal(0, 0.01, 3000)
    actions = 1.5 * indice[:, None] + rng.normal(0, 0.01, (3000, 2))
    g = Generateur(P["quantiles"], 2, [5], {"n_estimators": 5}, 0).fit(np.column_stack([indice, actions]))
    np.testing.assert_allclose(g.betas_, 1.5, atol=0.05)


def test_bootstrap_rejoue_des_blocs_contigus(rendements_synthetiques, prix_synthetiques):
    """Dans un bloc, les jours simulés sont des jours historiques consécutifs, toutes séries ensemble."""
    b = BootstrapBlocs(4).fit(rendements_synthetiques)
    d = depart(prix_synthetiques)
    r = np.vstack([b.tirer(d, [5], jour) for jour in range(4)])
    debut = np.flatnonzero((rendements_synthetiques == r[0]).all(axis=1))[0]
    np.testing.assert_array_equal(r, rendements_synthetiques[debut:debut + 4])
