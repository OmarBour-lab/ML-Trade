"""Étape DVC `collecter` : cours ajustés des actions et de l'indice (yfinance)."""
import pandas as pd
import yfinance as yf

from src.parametres import RACINE, lire_parametres

SORTIE = RACINE / "data" / "brut" / "prix.csv"


def collecter(p):
    tickers = p["actions"] + [p["indice"]]
    brut = yf.download(
        tickers,
        start=p["periode"]["debut"],
        end=p["periode"]["fin"],
        auto_adjust=True,  # cours ajustés (dividendes, divisions)
        progress=False,
        threads=False,
    )
    prix = brut["Close"][tickers]
    # On garde les jours de cotation de l'indice ; trous courts des actions comblés.
    prix = prix[prix[p["indice"]].notna()]
    prix = prix.ffill(limit=p["features"]["remplissage_max"])
    manquants = prix.columns[prix.isna().all()].tolist()
    if manquants:
        raise RuntimeError(f"Aucune donnée pour : {manquants}")
    prix.index = pd.to_datetime(prix.index).tz_localize(None)
    prix.index.name = "date"
    return prix


if __name__ == "__main__":
    prix = collecter(lire_parametres())
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    prix.to_csv(SORTIE)
    print(f"{len(prix)} jours, du {prix.index[0].date()} au {prix.index[-1].date()}")
    print(prix.isna().sum().to_string())
