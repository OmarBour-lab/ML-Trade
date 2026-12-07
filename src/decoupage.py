"""Découpage temporel avec purge. Jamais de mélange des dates.

Le découpage se fait sur les dates de bourse (une date = les 12 actions), pas sur
les lignes. La purge retire les `purge` dernières dates avant chaque période de
test : les étiquettes à 5 jours de l'entraînement ne voient alors aucun prix de
la période de test.
"""
import numpy as np


def separer_entrainement_test(jeu, debut_test, purge):
    dates = np.sort(jeu["date"].unique())
    dates_avant = dates[dates < debut_test]
    fin_entrainement = dates_avant[-purge - 1]
    entrainement = jeu[jeu["date"] <= fin_entrainement].reset_index(drop=True)
    test = jeu[jeu["date"] >= debut_test].reset_index(drop=True)
    return entrainement, test


class DecoupageTemporel:
    """Plis walk-forward à fenêtre croissante, avec purge.

    Les dates uniques sont coupées en `n_plis + 1` blocs consécutifs. Le pli k
    s'entraîne sur les blocs 0..k (sans les `purge` dernières dates) et se teste
    sur le bloc k + 1. Interface scikit-learn (split, get_n_splits), utilisable
    par FLAML et par CalibratedClassifierCV.
    """

    shuffle = False  # pour FLAML : ne pas permuter les indices

    def __init__(self, dates, n_plis, purge):
        self.dates = np.asarray(dates)
        self.n_plis = n_plis
        self.purge = purge

    def split(self, X=None, y=None, groups=None):
        uniques = np.sort(np.unique(self.dates))
        blocs = np.array_split(uniques, self.n_plis + 1)
        for k in range(self.n_plis):
            debut_test = blocs[k + 1][0]
            fin_test = blocs[k + 1][-1]
            avant = uniques[uniques < debut_test]
            fin_entrainement = avant[-self.purge - 1]
            yield (
                np.flatnonzero(self.dates <= fin_entrainement),
                np.flatnonzero((self.dates >= debut_test) & (self.dates <= fin_test)),
            )

    def get_n_splits(self, X=None, y=None, groups=None):
        return self.n_plis
