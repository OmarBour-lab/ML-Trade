"""Étape DVC `collecter` : cours ajustés des actions et de l'indice (yfinance).

Si Yahoo bloque yfinance, les réponses JSON de Yahoo peuvent être enregistrées à
la main dans `data/import/<ticker>.json` puis converties par
`python -m src.collecter --import` (même mise en forme).
"""
import json
import sys
import time

import pandas as pd
import yfinance as yf

from src.parametres import RACINE, lire_parametres

SORTIE = RACINE / "data" / "brut" / "prix.csv"
IMPORT = RACINE / "data" / "import"


def mettre_en_forme(prix, p):
    """Jours de cotation de l'indice, trous courts des actions comblés."""
    prix = prix[p["actions"] + [p["indice"]]]
    prix = prix[prix[p["indice"]].notna()]
    prix = prix.ffill(limit=p["features"]["remplissage_max"])
    manquants = prix.columns[prix.isna().all()].tolist()
    if manquants:
        raise RuntimeError(f"Aucune donnée pour : {manquants}")
    prix.index = pd.to_datetime(prix.index).tz_localize(None).normalize()
    prix.index.name = "date"
    return prix


def telecharger(p):
    tickers = p["actions"] + [p["indice"]]
    c = p["collecte"]
    for tentative in range(1, c["tentatives"] + 1):
        brut = yf.download(
            tickers,
            start=p["periode"]["debut"],
            end=p["periode"]["fin"],
            auto_adjust=True,  # cours ajustés (dividendes, divisions)
            progress=False,
            threads=False,
        )
        prix = brut["Close"] if len(brut) else pd.DataFrame(columns=tickers)
        vides = [t for t in tickers if t not in prix or prix[t].isna().all()]
        if not vides:
            return prix
        print(f"Tentative {tentative}/{c['tentatives']} : aucune donnée pour {vides}")
        if tentative < c["tentatives"]:
            time.sleep(c["attente"])
    raise RuntimeError("Yahoo ne renvoie pas de données : collecte abandonnée.")


def lire_import(p):
    """Lit les réponses JSON de l'API « chart » de Yahoo (cours ajusté = adjclose)."""
    series = {}
    for t in p["actions"] + [p["indice"]]:
        res = json.loads((IMPORT / f"{t}.json").read_text(encoding="utf-8"))["chart"]["result"][0]
        dates = pd.to_datetime(
            [s + res["meta"]["gmtoffset"] for s in res["timestamp"]], unit="s"
        ).normalize()
        series[t] = pd.Series(res["indicators"]["adjclose"][0]["adjclose"], index=dates, dtype=float)
    prix = pd.DataFrame(series)
    debut, fin = p["periode"]["debut"], p["periode"]["fin"]
    return prix.loc[debut:fin] if fin else prix.loc[debut:]


if __name__ == "__main__":
    p = lire_parametres()
    brut = lire_import(p) if "--import" in sys.argv else telecharger(p)
    prix = mettre_en_forme(brut, p)
    # la séance du jour peut être en cours : seules les séances terminées sont gardées
    aujourd_hui = pd.Timestamp.now(tz=p["collecte"]["fuseau"]).normalize().tz_localize(None)
    prix = prix[prix.index < aujourd_hui]
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    prix.to_csv(SORTIE)
    print(f"{len(prix)} jours, du {prix.index[0].date()} au {prix.index[-1].date()}")
    print(prix.isna().sum().to_string())
