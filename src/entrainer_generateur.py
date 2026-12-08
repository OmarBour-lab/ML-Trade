"""Étape DVC `entrainer_generateur` : générateur à quantiles et baseline (bootstrap par blocs).

Les deux sont ajustés sur les rendements de l'apprentissage seulement (jusqu'à la
purge de `purge` jours avant la validation). Ni la validation ni le test ne sont lus.
"""
import pandas as pd

from src.generateur import BootstrapBlocs, Generateur, rendements_log
from src.modeles import sauver_modele
from src.parametres import RACINE, lire_parametres


def lire_rendements(p):
    """Rendements log réels, colonnes : indice puis actions."""
    prix = pd.read_csv(RACINE / "data" / "brut" / "prix.csv", index_col="date", parse_dates=True)
    return rendements_log(prix[[p["indice"]] + p["actions"]])


def apprentissage(rendements, p):
    """Rendements jusqu'à la fin de l'apprentissage, purge retirée avant la validation."""
    dates = rendements.index[rendements.index < pd.Timestamp(p["decoupage"]["debut_validation"])]
    return rendements.loc[: dates[-p["purge"] - 1]]


if __name__ == "__main__":
    p = lire_parametres()
    g = p["generateur"]
    r = apprentissage(lire_rendements(p), p)
    generateur = Generateur(p["quantiles"], g["retards"], g["fenetres_volatilite"], g["lightgbm"], p["graine"])
    generateur.fit(r.to_numpy())
    sauver_modele(generateur, "generateur")
    sauver_modele(BootstrapBlocs(g["longueur_bloc"]).fit(r.to_numpy()), "bootstrap")
    print(f"Apprentissage : {len(r)} jours, {r.index[0].date()} -> {r.index[-1].date()}")
    print("Bêtas :", {a: round(float(b), 3) for a, b in zip(p["actions"], generateur.betas_)})
