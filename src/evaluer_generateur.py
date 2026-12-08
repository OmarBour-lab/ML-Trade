"""Étape DVC `evaluer_generateur` : réalisme du générateur face au bootstrap par blocs.

Pour chaque période, `trajectoires` simulations de `horizon_simulation` jours partent
du dernier cours réel avant la période ; leurs rendements sont comparés aux rendements
réels de la période (src/realisme.py).

- Validation (2023) : seule période utilisée pour la décision (règle de projet.md :
  le générateur est refusé s'il est moins réaliste que le bootstrap, c'est-à-dire si
  son score est plus élevé). S'il est refusé, le bootstrap est servi à sa place.
- Test (2024 et après) : mesuré une seule fois, pour noter les résultats.
"""
import json

import numpy as np
import pandas as pd

from src.entrainer_generateur import lire_rendements
from src.generateur import simuler
from src.modeles import DOSSIER, charger_modele
from src.parametres import RACINE, lire_parametres
from src.realisme import mesurer


def periodes(rendements, p):
    """(premier jour, dernier jour) des rendements réels de la validation et du test."""
    d = p["decoupage"]
    debut_validation, debut_test = pd.Timestamp(d["debut_validation"]), pd.Timestamp(d["debut_test"])
    fin_validation = rendements.index[rendements.index < debut_test][-p["purge"] - 1]
    return {"validation": (debut_validation, fin_validation), "test": (debut_test, rendements.index[-1])}


def evaluer(modele, prix, debut, reels, p):
    """Simule à partir des prix réels précédant `debut` et mesure le réalisme."""
    g = p["generateur"]
    horizon = g["horizon_simulation"]
    depart = prix[prix.index < debut].to_numpy()[-(modele.historique_necessaire + 1):]
    n = g["trajectoires"]
    # graines espacées de plus que l'horizon : les trajectoires ne partagent aucun tirage
    graines = p["graine"] + np.arange(n) * (horizon + 1)
    simules = simuler(modele, np.repeat(depart[None], n, axis=0), graines, 0, horizon)
    chemins = np.concatenate([np.repeat(depart[None, -1:], n, axis=0), simules], axis=1)
    return mesurer(np.diff(np.log(chemins), axis=1), reels, list(prix.columns),
                   g["retards_acf"], p["features"]["annee"])


if __name__ == "__main__":
    p = lire_parametres()
    colonnes = [p["indice"]] + p["actions"]
    prix = pd.read_csv(RACINE / "data" / "brut" / "prix.csv", index_col="date", parse_dates=True)[colonnes]
    rendements = lire_rendements(p)
    modeles = {nom: charger_modele(nom) for nom in ("generateur", "bootstrap")}

    resultats = {}
    for periode, (debut, fin) in periodes(rendements, p).items():
        reels = rendements.loc[debut:fin].to_numpy()
        resultats[periode] = {nom: evaluer(m, prix, debut, reels, p) for nom, m in modeles.items()}
        for nom in modeles:
            print(periode, nom, {k: round(v, 3) for k, v in resultats[periode][nom]["resume"].items()})

    # Décision sur la validation seulement
    score_g = resultats["validation"]["generateur"]["resume"]["score"]
    score_b = resultats["validation"]["bootstrap"]["resume"]["score"]
    retenu = "generateur" if score_g <= score_b else "bootstrap"
    raison = (f"score de réalisme en validation : générateur {score_g:.3f}, bootstrap {score_b:.3f} "
              f"(plus bas = plus réaliste) -> {retenu} retenu")
    print(raison)

    (DOSSIER / "generateur.json").write_text(
        json.dumps({"retenu": retenu, "raison": raison}, indent=2, ensure_ascii=False), encoding="utf-8")
    (RACINE / "metriques" / "generateur.json").write_text(
        json.dumps({"retenu": retenu, "raison": raison, **resultats}, indent=2, ensure_ascii=False),
        encoding="utf-8")
