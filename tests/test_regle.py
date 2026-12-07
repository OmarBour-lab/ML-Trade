import numpy as np
import pytest

from src.regle import PAS_D_AVIS, avis, choisir_seuil, decisions_effectives, frequences_de_base

FREQ = [0.25, 0.5, 0.25]


def test_frequences_de_base():
    assert frequences_de_base(np.array([0, 1, 1, 2])).tolist() == [0.25, 0.5, 0.25]


def test_classe_qui_depasse_le_plus_sa_frequence():
    # « conserver » est la plus probable (0,45) mais « acheter » dépasse le plus sa fréquence (+0,10)
    probas = np.array([[0.20, 0.45, 0.35]])
    assert avis(probas, FREQ, 0.05).tolist() == [2]


def test_pas_d_avis_sous_le_seuil():
    probas = np.array([[0.27, 0.46, 0.27], [0.10, 0.40, 0.50]])
    assert avis(probas, FREQ, 0.05).tolist() == [PAS_D_AVIS, 2]
    # seuil nul : il y a toujours un avis (la somme des écarts est nulle)
    assert PAS_D_AVIS not in avis(probas, FREQ, 0.0)


def test_pas_d_avis_compte_comme_conserver():
    assert decisions_effectives(np.array([PAS_D_AVIS, 0, 2])).tolist() == [1, 0, 2]


def test_choisir_seuil_garde_le_meilleur_f1():
    y = np.array([1, 1, 2, 0])
    # sans seuil, les deux premières lignes donnent de faux « acheter » / « vendre »
    probas = np.array([[0.24, 0.48, 0.28], [0.27, 0.49, 0.24], [0.1, 0.4, 0.5], [0.5, 0.4, 0.1]])
    assert choisir_seuil(y, probas, FREQ, [0.0, 0.05]) == pytest.approx(0.05)
