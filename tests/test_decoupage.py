import numpy as np
import pandas as pd
import pytest

from src.decoupage import decouper
from src.parametres import lire_parametres

P = lire_parametres()
PURGE = P["purge"]
DEBUT_VALIDATION = pd.Timestamp("2020-07-01")
DEBUT_TEST = pd.Timestamp("2021-01-01")


@pytest.fixture
def jeu():
    dates = pd.bdate_range("2019-01-01", "2021-12-31")
    return pd.DataFrame([(d, a) for d in dates for a in "ABC"], columns=["date", "action"])


@pytest.fixture
def periodes(jeu):
    return decouper(jeu, DEBUT_VALIDATION, DEBUT_TEST, PURGE)


def test_validation_purge_et_test_ne_se_chevauchent_pas(jeu, periodes):
    dates = pd.DatetimeIndex(np.sort(jeu["date"].unique()))
    apprentissage, validation, test = (set(df["date"]) for df in periodes)
    purge_1 = set(dates[dates < DEBUT_VALIDATION][-PURGE:])
    purge_2 = set(dates[dates < DEBUT_TEST][-PURGE:])
    ensembles = [apprentissage, purge_1, validation, purge_2, test]
    for i, a in enumerate(ensembles):
        assert a, "période vide"
        for b in ensembles[i + 1:]:
            assert not a & b
    # chaque période précède strictement la suivante
    for a, b in zip(ensembles, ensembles[1:]):
        assert max(a) < min(b)
    # aucune ligne perdue en dehors des purges
    assert sum(len(df) for df in periodes) + 2 * 3 * PURGE == len(jeu)


def test_exactement_purge_dates_entre_periodes(jeu, periodes):
    dates = pd.DatetimeIndex(np.sort(jeu["date"].unique()))
    for avant, apres in zip(periodes, periodes[1:]):
        ecart = dates.searchsorted(apres["date"].min()) - dates.searchsorted(avant["date"].max()) - 1
        assert ecart == PURGE


def test_etiquettes_ne_voient_pas_la_periode_suivante(jeu, periodes):
    """La dernière étiquette d'une période (t + horizon) s'arrête avant la suivante."""
    dates = pd.DatetimeIndex(np.sort(jeu["date"].unique()))
    for avant, apres in zip(periodes, periodes[1:]):
        i_fin = dates.searchsorted(avant["date"].max())
        assert dates[i_fin + P["horizon"]] < apres["date"].min()


def test_parametres_du_projet_dans_l_ordre():
    assert pd.Timestamp(P["decoupage"]["debut_validation"]) < pd.Timestamp(P["decoupage"]["debut_test"])
