import numpy as np
import pandas as pd
import pytest

from src.decoupage import DecoupageTemporel, separer_entrainement_test
from src.parametres import lire_parametres

P = lire_parametres()
PURGE = P["purge"]


@pytest.fixture
def jeu():
    dates = pd.bdate_range("2019-01-01", "2021-12-31")
    actions = ["A", "B", "C"]
    return pd.DataFrame(
        [(d, a) for d in dates for a in actions], columns=["date", "action"]
    )


def test_aucune_date_de_test_dans_entrainement_ni_purge(jeu):
    debut_test = pd.Timestamp("2021-01-01")
    entrainement, test = separer_entrainement_test(jeu, debut_test, PURGE)
    dates = pd.DatetimeIndex(np.sort(jeu["date"].unique()))
    dates_entrainement = set(entrainement["date"])
    dates_test = set(test["date"])
    purge = set(dates[dates < debut_test][-PURGE:])
    assert not dates_entrainement & dates_test
    assert not dates_entrainement & purge
    assert not dates_test & purge
    assert len(purge) == PURGE and all(isinstance(d, pd.Timestamp) for d in purge)
    # exactement `purge` dates de bourse entre la fin de l'entraînement et le test
    i_fin = dates.searchsorted(max(dates_entrainement))
    i_debut = dates.searchsorted(min(dates_test))
    assert i_debut - i_fin - 1 == PURGE
    # toutes les lignes sont dans l'un des trois ensembles
    assert len(entrainement) + len(test) + 3 * PURGE == len(jeu)


def test_etiquettes_entrainement_ne_voient_pas_le_test(jeu):
    """La dernière étiquette d'entraînement (t + horizon) s'arrête avant le test."""
    debut_test = pd.Timestamp("2021-01-01")
    entrainement, _ = separer_entrainement_test(jeu, debut_test, PURGE)
    dates = pd.DatetimeIndex(np.sort(jeu["date"].unique()))
    i_fin = dates.searchsorted(entrainement["date"].max())
    assert dates[i_fin + P["horizon"]] < debut_test


def test_plis_walk_forward(jeu):
    decoupage = DecoupageTemporel(jeu["date"].values, n_plis=4, purge=PURGE)
    plis = list(decoupage.split())
    assert len(plis) == decoupage.get_n_splits() == 4
    dates = pd.DatetimeIndex(np.sort(jeu["date"].unique()))
    fin_precedente = None
    for idx_entrainement, idx_test in plis:
        d_ent = jeu["date"].values[idx_entrainement]
        d_test = jeu["date"].values[idx_test]
        assert d_ent.max() < d_test.min()  # le passé seulement
        ecart = dates.searchsorted(d_test.min()) - dates.searchsorted(d_ent.max()) - 1
        assert ecart == PURGE
        if fin_precedente is not None:
            assert d_ent.max() > fin_precedente  # fenêtre croissante
        fin_precedente = d_ent.max()
