import pandas as pd
import pytest

from src.backtest import positions_depuis_avis, simuler
from src.evaluer import avis

import numpy as np

DATES = pd.bdate_range("2024-01-01", periods=4)


def test_frais_achat_puis_vente_prix_constant():
    prix = pd.DataFrame({"A": [10.0] * 4}, index=DATES)
    positions = pd.DataFrame({"A": [1.0, 1.0, 0.0, 0.0]}, index=DATES)
    valeur, nb = simuler(prix, positions, frais=0.01)
    assert nb == 2
    assert valeur.iloc[-1] == pytest.approx(0.99 * 0.99)


def test_gain_pendant_la_detention_seulement():
    prix = pd.DataFrame({"A": [10.0, 20.0, 40.0, 80.0]}, index=DATES)
    # achat à la clôture du jour 1 (prix 20) : on gagne 20 -> 40, puis vente
    positions = pd.DataFrame({"A": [0.0, 1.0, 0.0, 0.0]}, index=DATES)
    valeur, _ = simuler(prix, positions, frais=0.0)
    assert valeur.iloc[-1] == pytest.approx(2.0)


def test_portefeuille_a_parts_egales():
    prix = pd.DataFrame({"A": [10.0, 20.0, 20.0, 20.0], "B": [10.0] * 4}, index=DATES)
    positions = pd.DataFrame(1.0, index=DATES, columns=["A", "B"])
    valeur, nb = simuler(prix, positions, frais=0.0)
    assert nb == 2
    assert valeur.iloc[-1] == pytest.approx(1.5)


def test_conserver_et_pas_d_avis_gardent_la_position():
    avis_par_date = pd.DataFrame({"A": [2, 1, -1, 0]}, index=DATES)  # acheter, conserver, pas d'avis, vendre
    assert positions_depuis_avis(avis_par_date, DATES)["A"].tolist() == [1, 1, 1, 0]


def test_pas_d_avis_sous_le_seuil():
    probas = np.array([[0.2, 0.3, 0.5], [0.1, 0.2, 0.7]])
    assert avis(probas, 0.55).tolist() == [-1, 2]
