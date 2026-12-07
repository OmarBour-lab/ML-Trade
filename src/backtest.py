"""Étape DVC `backtest` : conseiller, baseline et « acheter et garder », frais inclus.

Règles (période de test) :
- capital réparti à parts égales entre les actions, au départ en liquide ;
- une décision tous les `horizon` jours, au cours de clôture du jour de décision ;
- « acheter » : position ouverte ; « vendre » : retour en liquide (pas de vente à
  découvert) ; « conserver » et « pas d'avis » : position inchangée ;
- `frais` payés sur chaque achat et chaque vente ;
- « acheter et garder » achète tout le premier jour (frais d'entrée payés).
"""
import json

import numpy as np
import pandas as pd

from src.evaluer import avis
from src.modeles import charger_modele, colonnes_variables
from src.parametres import RACINE, lire_parametres

VENDRE, ACHETER = 0, 2


def positions_depuis_avis(avis_par_date, dates):
    """avis_par_date : DataFrame (dates de décision x actions) -> positions 0/1 chaque jour."""
    positions = pd.DataFrame(np.nan, index=avis_par_date.index, columns=avis_par_date.columns)
    positions[avis_par_date == ACHETER] = 1.0
    positions[avis_par_date == VENDRE] = 0.0
    return positions.reindex(dates).ffill().fillna(0.0)


def simuler(prix, positions, frais):
    """Valeur du portefeuille (base 1) ; positions fixées à la clôture de chaque jour."""
    rendements = prix.pct_change().fillna(0.0)
    tenue = positions.shift(1).fillna(0.0)  # position détenue pendant la journée
    changement = (positions - tenue).abs()
    valeur = (1 + tenue * rendements) * (1 - frais * changement)
    poches = valeur.cumprod()  # une poche par action
    return poches.mean(axis=1), int(changement.values.sum())


def mesures(valeur, nb_operations, jours_par_an):
    r = valeur.pct_change().dropna()
    return {
        "rendement_total": round(float(valeur.iloc[-1] - 1), 4),
        "rendement_annualise": round(float(valeur.iloc[-1] ** (jours_par_an / len(r)) - 1), 4),
        "drawdown_max": round(float((valeur / valeur.cummax() - 1).min()), 4),
        # Sharpe nul si la valeur ne bouge jamais (aucune position prise)
        "sharpe": round(float(r.mean() / r.std() * np.sqrt(jours_par_an)), 4) if r.std() > 0 else 0.0,
        "nombre_operations": nb_operations,
    }


if __name__ == "__main__":
    p = lire_parametres()
    test = pd.read_parquet(RACINE / "data" / "features" / "test.parquet")
    prix = pd.read_csv(RACINE / "data" / "brut" / "prix.csv", index_col="date", parse_dates=True)
    dates = pd.DatetimeIndex(sorted(test["date"].unique()))
    prix = prix.loc[dates, p["actions"]]
    dates_decision = dates[:: p["horizon"]]
    decisions = test[test["date"].isin(dates_decision)]
    jours_par_an = p["features"]["annee"]  # 252 jours de bourse

    resultats, courbes = {}, {}
    for nom in ("conseiller", "baseline"):
        probas = charger_modele(nom).predict_proba(decisions[colonnes_variables(decisions)])
        a = decisions[["date", "action"]].assign(avis=avis(probas, p["seuil_confiance"]))
        avis_par_date = a.pivot(index="date", columns="action", values="avis")[p["actions"]]
        valeur, nb = simuler(prix, positions_depuis_avis(avis_par_date, dates), p["frais"])
        resultats[nom], courbes[nom] = mesures(valeur, nb, jours_par_an), valeur

    toujours = pd.DataFrame(1.0, index=dates, columns=p["actions"])
    valeur, nb = simuler(prix, toujours, p["frais"])
    resultats["acheter_et_garder"], courbes["acheter_et_garder"] = mesures(valeur, nb, jours_par_an), valeur
    resultats["periode"] = {"debut": str(dates[0].date()), "fin": str(dates[-1].date())}

    (RACINE / "metriques").mkdir(exist_ok=True)
    (RACINE / "metriques" / "backtest.json").write_text(json.dumps(resultats, indent=2), encoding="utf-8")
    (RACINE / "plots").mkdir(exist_ok=True)
    pd.DataFrame(courbes).rename_axis("date").round(5).to_csv(RACINE / "plots" / "backtest.csv")
    print(json.dumps(resultats, indent=2))
