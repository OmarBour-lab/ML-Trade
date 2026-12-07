import numpy as np
import pandas as pd
import pytest

from src.features import beta, calculer_variables, ecart_moyenne_mobile, etiquettes, macd, rsi
from src.parametres import lire_parametres


def serie(valeurs):
    return pd.Series(valeurs, index=pd.bdate_range("2020-01-01", periods=len(valeurs)), dtype=float)


def test_rsi_calcul_a_la_main():
    prix = serie([10, 11, 10.5, 11.5, 12, 11])
    n = 3
    # Lissage de Wilder écrit en boucle, indépendamment de pandas.ewm
    variations = np.diff(prix.values)
    h = b = None
    for i, d in enumerate(variations):
        gain, perte = max(d, 0), max(-d, 0)
        h = gain if h is None else h + (gain - h) / n
        b = perte if b is None else b + (perte - b) / n
    attendu = 100 - 100 / (1 + h / b)
    assert rsi(prix, n).iloc[-1] == pytest.approx(attendu)


def test_rsi_extremes():
    assert rsi(serie(range(1, 40)), 14).iloc[-1] == pytest.approx(100)
    assert rsi(serie(range(40, 1, -1)), 14).iloc[-1] == pytest.approx(0)


def test_macd_nul_sur_prix_constant():
    for composante in macd(serie([50.0] * 60), 12, 26, 9):
        assert composante.abs().max() == pytest.approx(0)


def test_macd_positif_en_tendance_haussiere():
    ligne, _, _ = macd(serie(np.linspace(10, 30, 80)), 12, 26, 9)
    assert ligne.iloc[-1] > 0


def test_ecart_moyenne_mobile():
    prix = serie([1, 2, 3, 4])
    # moyenne des 3 derniers = 3, prix = 4 -> écart = 4/3 - 1
    assert ecart_moyenne_mobile(prix, 3).iloc[-1] == pytest.approx(1 / 3)
    assert ecart_moyenne_mobile(prix, 3).iloc[:2].isna().all()


def test_beta_retrouve_le_coefficient():
    rng = np.random.default_rng(0)
    r_indice = serie(rng.normal(0, 0.01, 200))
    assert beta(2 * r_indice, r_indice, 60).iloc[-1] == pytest.approx(2)
    assert beta(r_indice + 0.001, r_indice, 60).iloc[-1] == pytest.approx(1)


def test_etiquettes():
    prix = serie([100, 100, 103, 97, 100, 100, 100])
    e = etiquettes(prix, horizon=2, seuil=0.02)
    # 100->103 : acheter ; 100->97 : vendre ; 103->100 : vendre ; 97->100 : acheter ; 100->100 : conserver
    assert e.iloc[:5].tolist() == [2, 0, 0, 2, 1]
    assert e.iloc[5:].isna().all()


def test_variables_sans_futur():
    """Modifier un prix futur ne change pas les variables du passé."""
    p = lire_parametres()
    rng = np.random.default_rng(1)
    indice = serie(100 * np.exp(np.cumsum(rng.normal(0, 0.01, 400))))
    action = serie(50 * np.exp(np.cumsum(rng.normal(0, 0.015, 400))))
    v1 = calculer_variables(action, indice, p["features"])
    action2 = action.copy()
    action2.iloc[350:] *= 1.5
    v2 = calculer_variables(action2, indice, p["features"])
    pd.testing.assert_frame_equal(v1.iloc[:350], v2.iloc[:350])
    assert v1.iloc[-1].notna().all()
