"""Explications du voyant (bouton « Pourquoi ? ») : SHAP et phrases-modèles, sans LLM.

SHAP explique le modèle sous la calibration (la calibration sigmoïde est
croissante pour chaque classe et ne change donc pas le sens des raisons) :
- régression logistique (pipeline normalisation + modèle linéaire) :
  `LinearExplainer`, exact et déterministe, sans données de fond (la moyenne
  d'apprentissage est celle de la normalisation) ;
- modèle à arbres (LightGBM, XGBoost) : `TreeExplainer`, exact lui aussi.
"""
import re

import numpy as np
import shap
from sklearn.pipeline import Pipeline

from src.features import CLASSES


def modele_sous_calibration(modele):
    """Modèle ajusté placé sous `CalibratedClassifierCV(FrozenEstimator(...))`."""
    return modele.calibrated_classifiers_[0].estimator.estimator


def contributions(modele, X):
    """Valeurs SHAP, de forme (lignes, variables, classes), en log-odds."""
    interne = modele_sous_calibration(modele)
    if isinstance(interne, Pipeline):
        normalisation, lineaire = interne[:-1], interne[-1]
        Z = normalisation.transform(X)
        n = Z.shape[1]
        explication = shap.LinearExplainer(lineaire, masker=(np.zeros(n), np.eye(n)))(Z)
    else:
        explication = shap.TreeExplainer(interne)(X)
    return np.asarray(explication.values)


def pourcent(v, decimales=1):
    """0.0234 -> « +2,3 % » (format français)."""
    return f"{v * 100:+.{decimales}f} %".replace(".", ",")


def decrire(variable, v):
    """Constat chiffré sur une variable, en français."""
    if m := re.fullmatch(r"indice_rendement_(\d+)j", variable):
        return f"l'indice a varié de {pourcent(v)} sur {m[1]} jour(s)"
    if m := re.fullmatch(r"rendement_(\d+)j", variable):
        return f"l'action a varié de {pourcent(v)} sur {m[1]} jour(s)"
    if m := re.fullmatch(r"ecart_mm(\d+)", variable):
        return f"le cours est à {pourcent(v)} de sa moyenne sur {m[1]} jours"
    textes = {
        "rsi": f"le RSI (force relative) est à {v:.0f} sur 100",
        "macd": f"le MACD vaut {pourcent(v, 2)} du cours",
        "macd_signal": f"la ligne de signal du MACD vaut {pourcent(v, 2)} du cours",
        "macd_histogramme": f"l'écart entre le MACD et son signal vaut {pourcent(v, 2)} du cours",
        "volatilite": f"la volatilité quotidienne récente est de {pourcent(v)}".replace("+", ""),
        "distance_plus_haut": f"le cours est à {pourcent(v)} de son plus haut sur 52 semaines",
        "distance_plus_bas": f"le cours est à {pourcent(v)} de son plus bas sur 52 semaines",
        "beta": f"le bêta face à l'indice est de {v:.2f}".replace(".", ","),
    }
    return textes[variable]


def raisons(valeurs_shap, ligne, classe, nb):
    """Les `nb` variables qui poussent le plus vers `classe`, en phrases.

    valeurs_shap : (variables, classes) pour une action ; ligne : Series des variables.
    """
    poussee = valeurs_shap[:, classe]
    ordre = [i for i in np.argsort(-poussee) if poussee[i] > 0][:nb]
    return [
        f"{majuscule(decrire(ligne.index[i], ligne.iloc[i]))}, ce qui pousse vers « {CLASSES[classe]} »."
        for i in ordre
    ]


def majuscule(texte):
    """Première lettre en majuscule, sans toucher aux sigles (RSI, MACD)."""
    return texte[:1].upper() + texte[1:]
