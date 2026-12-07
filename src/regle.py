"""Règle de décision du conseiller (projet.md, « Le concept »).

Le voyant affiche la classe dont la probabilité calibrée dépasse le plus sa
fréquence de base. Si cet écart est sous le seuil, le voyant est « pas d'avis » (-1).
"""
import numpy as np
from sklearn.metrics import f1_score

PAS_D_AVIS = -1
CONSERVER = 1


def frequences_de_base(y, n_classes=3):
    return np.bincount(y, minlength=n_classes) / len(y)


def avis(probas, frequences, seuil):
    ecart = probas - np.asarray(frequences)
    classe = ecart.argmax(axis=1)
    return np.where(ecart.max(axis=1) < seuil, PAS_D_AVIS, classe)


def decisions_effectives(a):
    """Sans avis, le joueur ne bouge pas : « pas d'avis » compte comme « conserver »."""
    return np.where(a == PAS_D_AVIS, CONSERVER, a)


def f1_regle(y, probas, frequences, seuil):
    return f1_score(y, decisions_effectives(avis(probas, frequences, seuil)), average="macro")


def choisir_seuil(y, probas, frequences, candidats):
    """Seuil qui maximise le F1 macro de la règle (à appeler sur la validation seulement)."""
    scores = [f1_regle(y, probas, frequences, s) for s in candidats]
    return candidats[int(np.argmax(scores))]
