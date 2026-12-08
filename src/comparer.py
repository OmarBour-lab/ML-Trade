"""Étape DVC `comparer` : références naïves, pour situer les deux modèles retenus.

Rien n'est choisi ici et aucun modèle du jeu n'est réentraîné : les choix sont déjà faits
(validation). Les références sont jugées avec exactement les mêmes outils que les modèles :

- conseiller : « toujours conserver » et « hasard selon les fréquences », règle du voyant
  avec un seuil choisi en validation, F1 macro et backtest avec frais ; sur la validation
  (comme tous les choix) et sur le test (à titre indicatif) ;
- générateur : marche aléatoire gaussienne (rendements indépendants d'un jour à l'autre,
  moyenne et corrélations de l'apprentissage), même score de réalisme que le générateur et
  le bootstrap par blocs.
"""
import json

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator
from sklearn.dummy import DummyClassifier

from src.backtest import acheter_et_garder, backtester, lire_prix
from src.entrainer_conseiller import juger
from src.entrainer_generateur import apprentissage, lire_rendements
from src.evaluer import brier_multiclasse
from src.evaluer import evaluer as mesures_classification
from src.evaluer_generateur import evaluer, periodes
from src.modeles import charger_modele, charger_regles, colonnes_variables
from src.parametres import RACINE, lire_parametres

CONSERVER = 1


class MarcheAleatoire(BaseEstimator):
    """Référence naïve du générateur : rendements log gaussiens, indépendants d'un jour à
    l'autre, de moyenne et de covariance (donc corrélations) estimées sur l'apprentissage.
    Tirage reproductible du jour `jour` : default_rng(graine + jour)."""

    historique_necessaire = 0

    def fit(self, rendements):
        rendements = np.asarray(rendements)
        self.moyenne_ = rendements.mean(axis=0)
        self.cholesky_ = np.linalg.cholesky(np.cov(rendements.T))
        return self

    def tirer(self, prix, graines, jour):
        z = np.stack([np.random.default_rng(int(g) + jour).standard_normal(len(self.moyenne_)) for g in graines])
        return self.moyenne_ + z @ self.cholesky_.T


def references_conseiller(Xa, ya, graine):
    """Classifieurs sans apprentissage utile (scikit-learn), ajustés sur l'apprentissage."""
    return {
        "toujours_conserver": DummyClassifier(strategy="constant", constant=CONSERVER).fit(Xa, ya),
        "hasard_frequences": DummyClassifier(strategy="stratified", random_state=graine).fit(Xa, ya),
    }


def noter(periode, prix, modele, frequences, seuil, p):
    """Mêmes mesures que l'étape `evaluer` (F1 de la règle, Brier, avis…) et backtest avec frais."""
    X, y = periode[colonnes_variables(periode)], periode["etiquette"].values
    backtest, _ = backtester(periode, prix, modele, frequences, seuil, p)
    return {"seuil": seuil, **mesures_classification(y, modele.predict_proba(X), frequences, seuil),
            "backtest": backtest}


def brier_sans_information(periode, frequences):
    """Brier obtenu en annonçant toujours les fréquences de base : un modèle utile fait mieux (plus bas)."""
    y = periode["etiquette"].values
    return round(brier_multiclasse(y, np.tile(frequences, (len(y), 1))), 4)


def comparer_conseiller(p):
    dossier = RACINE / "data" / "features"
    jeux = {nom: pd.read_parquet(dossier / f"{nom}.parquet") for nom in ("apprentissage", "validation", "test")}
    prix = lire_prix()
    regles = charger_regles()
    frequences = regles["frequences"]
    a = jeux["apprentissage"]
    modeles = {"conseiller": (charger_modele("conseiller"), regles["conseiller"]["seuil"])}
    for nom, m in references_conseiller(a[colonnes_variables(a)], a["etiquette"], p["graine"]).items():
        # seuil des références choisi en validation, comme pour le conseiller
        modeles[nom] = (m, juger(nom, m, jeux["validation"], prix, frequences, p)["seuil"])
    resultats = {}
    for periode in ("validation", "test"):
        resultats[periode] = {nom: noter(jeux[periode], prix, m, frequences, s, p) for nom, (m, s) in modeles.items()}
        resultats[periode]["acheter_et_garder"] = {"backtest": acheter_et_garder(jeux[periode], prix, p)[0]}
        resultats[periode]["brier_sans_information"] = brier_sans_information(jeux[periode], frequences)
    return resultats


def comparer_generateur(p):
    colonnes = [p["indice"]] + p["actions"]
    prix = pd.read_csv(RACINE / "data" / "brut" / "prix.csv", index_col="date", parse_dates=True)[colonnes]
    rendements = lire_rendements(p)
    modele = MarcheAleatoire().fit(apprentissage(rendements, p).to_numpy())
    resultats = {}
    for periode, (debut, fin) in periodes(rendements, p).items():
        mesure = evaluer(modele, prix, debut, rendements.loc[debut:fin].to_numpy(), p)
        resultats[periode] = {"marche_aleatoire": mesure["resume"]}
    return resultats


if __name__ == "__main__":
    p = lire_parametres()
    resultats = {"conseiller": comparer_conseiller(p), "generateur": comparer_generateur(p)}
    (RACINE / "metriques" / "comparaison.json").write_text(
        json.dumps(resultats, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(resultats, indent=2, ensure_ascii=False))
