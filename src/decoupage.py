"""Découpage temporel en trois périodes, avec purge. Jamais de mélange des dates.

apprentissage | purge | validation | purge | test

Le découpage se fait sur les dates de bourse (une date = les 12 actions), pas sur
les lignes. Chaque purge retire les `purge` dernières dates avant la période
suivante : les étiquettes à 5 jours d'une période ne voient alors aucun prix de
la suivante.
- validation : sert à TOUS les choix (FLAML, calibration, seuil, modèle retenu) ;
- test : évalué une seule fois, pour noter les résultats.
"""
import numpy as np


def _fin_avant(dates, debut, purge):
    """Dernière date gardée avant `debut`, après avoir retiré `purge` dates."""
    return dates[dates < debut][-purge - 1]


def decouper(jeu, debut_validation, debut_test, purge):
    dates = np.sort(jeu["date"].unique())
    fin_apprentissage = _fin_avant(dates, debut_validation, purge)
    fin_validation = _fin_avant(dates, debut_test, purge)
    apprentissage = jeu[jeu["date"] <= fin_apprentissage]
    validation = jeu[(jeu["date"] >= debut_validation) & (jeu["date"] <= fin_validation)]
    test = jeu[jeu["date"] >= debut_test]
    return [df.reset_index(drop=True) for df in (apprentissage, validation, test)]
