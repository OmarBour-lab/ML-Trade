"""Rapport de dérive (Evidently) : données récentes et prédictions journalisées.

Trois comparaisons, chacune dans un rapport HTML Evidently :
1. `variables` : variables du conseiller sur les derniers jours réels / apprentissage ;
2. `predictions` : probabilités et voyants journalisés par `/conseil` / ceux du
   conseiller sur la validation ;
3. `rendements` : rendements journalisés par `/simuler` / derniers rendements réels.

La dérive est informative : elle ne bloque pas le réentraînement (projet.md).
Lancement seul : python -m src.derive
"""
import json
from datetime import date

import numpy as np
import pandas as pd
from evidently import Report
from evidently.presets import DataDriftPreset

from src.features import CLASSES, calculer_variables
from src.journal import lire_journal
from src.modeles import colonnes_variables
from src.parametres import RACINE, lire_parametres
from src.regle import PAS_D_AVIS, avis


def en_derive(methode, valeur, seuil):
    """Evidently choisit la méthode selon les données : p-value (dérive si < seuil) ou distance (≥ seuil)."""
    return bool(valeur < seuil if "p_value" in methode else valeur >= seuil)


def comparer(reference, courant, nom, dossier, jour):
    """Rapport HTML Evidently et résumé : part et liste des colonnes en dérive."""
    if courant.empty:
        return {"comparaison": nom, "statut": "aucune donnée récente", "lignes_reference": len(reference)}
    rapport = Report([DataDriftPreset()]).run(current_data=courant, reference_data=reference)
    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / f"derive_{nom}_{jour}.html"
    rapport.save_html(str(chemin))
    colonnes, part = [], None
    for m in rapport.dict()["metrics"]:
        c = m["config"]
        if c["type"].endswith("DriftedColumnsCount"):
            part = m["value"]["share"]
        elif c["type"].endswith("ValueDrift"):
            colonnes.append({"colonne": c["column"], "methode": c["method"], "valeur": round(m["value"], 4),
                             "seuil": c["threshold"], "derive": en_derive(c["method"], m["value"], c["threshold"])})
    return {
        "comparaison": nom,
        "statut": "ok",
        "lignes_reference": len(reference),
        "lignes_courantes": len(courant),
        "part_colonnes_en_derive": part,
        "colonnes_en_derive": [c["colonne"] for c in colonnes if c["derive"]],
        "detail": colonnes,
        "rapport_html": chemin.name,
    }


def variables_recentes(prix, p):
    """Variables du conseiller sur les `jours_recents` derniers jours réels, toutes actions."""
    n = p["surveillance"]["jours_recents"]
    return pd.concat(
        [calculer_variables(prix[a], prix[p["indice"]], p["features"]).tail(n) for a in p["actions"]],
        ignore_index=True,
    )


def tableau_predictions(probas, voyants):
    """Une ligne par avis : probabilités par classe et voyant affiché."""
    t = pd.DataFrame(probas, columns=[f"proba_{CLASSES[k]}" for k in CLASSES])
    t["voyant"] = ["pas_d_avis" if v == PAS_D_AVIS else CLASSES[v] for v in voyants]
    return t


def predictions_journalisees(lignes):
    rangs = [pr for l in lignes if l["route"] == "conseil" for pr in l["predictions"]]
    t = pd.DataFrame([{f"proba_{k}": v for k, v in pr["probabilites"].items()} for pr in rangs])
    if rangs:
        t["voyant"] = [pr["voyant"] for pr in rangs]
    return t


def rendements_journalises(lignes):
    return pd.DataFrame([jour for l in lignes if l["route"] == "simuler" for jour in l["rendements"]])


def produire_rapport(racine=RACINE, p=None, jour=None):
    """Les trois comparaisons ; résumé écrit dans `rapports/derive_<jour>.json`."""
    import skops.io as sio

    p = p or lire_parametres()
    jour = jour or date.today().isoformat()
    s = p["surveillance"]
    dossier = racine / s["rapports"]
    prix = pd.read_csv(racine / "data" / "brut" / "prix.csv", index_col="date")
    apprentissage = pd.read_parquet(racine / "data" / "features" / "apprentissage.parquet")
    validation = pd.read_parquet(racine / "data" / "features" / "validation.parquet")
    chemin = racine / "models" / "conseiller.skops"
    modele = sio.load(chemin, trusted=sio.get_untrusted_types(file=chemin))
    regles = json.loads((racine / "models" / "conseiller.json").read_text(encoding="utf-8"))
    lignes = lire_journal(racine / s["journal"], s["jours_journal"])

    colonnes = colonnes_variables(apprentissage)
    probas = modele.predict_proba(validation[colonnes])
    reference_predictions = tableau_predictions(
        probas, avis(probas, np.asarray(regles["frequences"]), regles["conseiller"]["seuil"]))
    series = [p["indice"]] + p["actions"]
    rendements_reels = np.log(prix[series]).diff().dropna().tail(s["jours_recents"])

    resume = {
        "jour": jour,
        "journal": {"jours": s["jours_journal"], "lignes": len(lignes)},
        "comparaisons": [
            comparer(apprentissage[colonnes], variables_recentes(prix, p)[colonnes], "variables", dossier, jour),
            comparer(reference_predictions, predictions_journalisees(lignes), "predictions", dossier, jour),
            comparer(rendements_reels.reset_index(drop=True), rendements_journalises(lignes), "rendements",
                     dossier, jour),
        ],
    }
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / f"derive_{jour}.json").write_text(json.dumps(resume, indent=2, ensure_ascii=False), encoding="utf-8")
    return resume


if __name__ == "__main__":
    for c in produire_rapport()["comparaisons"]:
        print(c["comparaison"], c["statut"], c.get("part_colonnes_en_derive"), c.get("colonnes_en_derive"))
