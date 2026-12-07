"""Étape DVC `features` : variables du conseiller, étiquettes à 5 jours et découpage.

Les variables se calculent uniquement à partir des prix (action + indice), pour
pouvoir être recalculées sur des prix simulés. Elles sont sans unité (rendements,
rapports), car un seul modèle sert pour toutes les actions.
"""
import numpy as np
import pandas as pd

from src.decoupage import decouper
from src.parametres import RACINE, lire_parametres

CLASSES = {0: "vendre", 1: "conserver", 2: "acheter"}


def rsi(prix, n):
    """RSI de Wilder (moyennes exponentielles de paramètre 1/n)."""
    variation = prix.diff()
    hausse = variation.clip(lower=0).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    baisse = (-variation.clip(upper=0)).ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    return 100 - 100 / (1 + hausse / baisse)


def macd(prix, rapide, lente, signal):
    """MACD, ligne de signal et histogramme, divisés par le prix (sans unité)."""
    ligne = prix.ewm(span=rapide, adjust=False).mean() - prix.ewm(span=lente, adjust=False).mean()
    ligne_signal = ligne.ewm(span=signal, adjust=False).mean()
    return ligne / prix, ligne_signal / prix, (ligne - ligne_signal) / prix


def ecart_moyenne_mobile(prix, n):
    return prix / prix.rolling(n).mean() - 1


def beta(r_action, r_indice, n):
    """Bêta glissant : cov(action, indice) / var(indice) sur n jours."""
    return r_action.rolling(n).cov(r_indice) / r_indice.rolling(n).var()


def calculer_variables(prix_action, prix_indice, f):
    """Variables du conseiller pour une action (index = dates)."""
    r1 = prix_action.pct_change()
    r1_indice = prix_indice.pct_change()
    v = pd.DataFrame(index=prix_action.index)
    for n in f["rendements"]:
        v[f"rendement_{n}j"] = prix_action.pct_change(n)
        v[f"indice_rendement_{n}j"] = prix_indice.pct_change(n)
    for n in f["mm"]:
        v[f"ecart_mm{n}"] = ecart_moyenne_mobile(prix_action, n)
    v["rsi"] = rsi(prix_action, f["rsi"])
    v["macd"], v["macd_signal"], v["macd_histogramme"] = macd(prix_action, *f["macd"])
    v["volatilite"] = r1.rolling(f["volatilite"]).std()
    v["distance_plus_haut"] = prix_action / prix_action.rolling(f["annee"]).max() - 1
    v["distance_plus_bas"] = prix_action / prix_action.rolling(f["annee"]).min() - 1
    v["beta"] = beta(r1, r1_indice, f["beta"])
    return v


def etiquettes(prix_action, horizon, seuil):
    """0 = vendre, 1 = conserver, 2 = acheter, selon le rendement à `horizon` jours.

    NaN pour les derniers jours, dont le futur n'est pas connu.
    """
    futur = prix_action.shift(-horizon) / prix_action - 1
    classe = pd.Series(1.0, index=prix_action.index)
    classe[futur > seuil] = 2
    classe[futur < -seuil] = 0
    classe[futur.isna()] = np.nan
    return classe


def construire_jeu(prix, p):
    """Tableau long (date, action) : variables + étiquette, lignes incomplètes retirées."""
    morceaux = []
    for action in p["actions"]:
        v = calculer_variables(prix[action], prix[p["indice"]], p["features"])
        v["etiquette"] = etiquettes(prix[action], p["horizon"], p["seuil"])
        v["action"] = action
        morceaux.append(v)
    jeu = pd.concat(morceaux).replace([np.inf, -np.inf], np.nan).dropna()
    jeu["etiquette"] = jeu["etiquette"].astype(int)
    return jeu.reset_index().sort_values(["date", "action"], ignore_index=True)


if __name__ == "__main__":
    p = lire_parametres()
    prix = pd.read_csv(RACINE / "data" / "brut" / "prix.csv", index_col="date", parse_dates=True)
    jeu = construire_jeu(prix, p)
    d = p["decoupage"]
    periodes = dict(zip(
        ("apprentissage", "validation", "test"),
        decouper(jeu, pd.Timestamp(d["debut_validation"]), pd.Timestamp(d["debut_test"]), p["purge"]),
    ))
    dossier = RACINE / "data" / "features"
    dossier.mkdir(parents=True, exist_ok=True)
    for nom, df in periodes.items():
        df.to_parquet(dossier / f"{nom}.parquet", index=False)
    # Export pour l'exploration dans Orange (étiquette en clair) :
    # entraînement = apprentissage + validation, test à part.
    orange = RACINE / "data" / "orange"
    orange.mkdir(parents=True, exist_ok=True)
    exports = {
        "entrainement": pd.concat([periodes["apprentissage"], periodes["validation"]]),
        "test": periodes["test"],
    }
    for nom, df in exports.items():
        df.assign(etiquette=df["etiquette"].map(CLASSES)).to_csv(orange / f"{nom}.csv", index=False)
    for nom, df in periodes.items():
        repartition = df["etiquette"].map(CLASSES).value_counts(normalize=True).round(3).to_dict()
        print(f"{nom} : {len(df)} lignes, {df['date'].min().date()} -> {df['date'].max().date()}, {repartition}")
