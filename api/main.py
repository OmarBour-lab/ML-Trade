"""API FastAPI sans état : sert le conseiller et le générateur de prix.

Lancement : uvicorn api.main:creer_app --factory
"""
import json
from pathlib import Path
from typing import Annotated, Literal

import numpy as np
import pandas as pd
import skops.io as sio
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, model_validator
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

from src.expliquer import contributions, raisons
from src.features import CLASSES, calculer_variables
from src.generateur import simuler
from src.journal import Journal
from src.parametres import RACINE, lire_parametres
from src.regle import PAS_D_AVIS, avis

P = lire_parametres()
MIN_PRIX = P["features"]["annee"]  # 52 semaines : la variable la plus longue à calculer
MAX_PRIX = P["api"]["longueur_max"]
AVERTISSEMENT = "Simulation pédagogique : ce n'est pas un conseil financier."
SANS_AVIS = "Aucune classe ne se détache assez de sa fréquence habituelle : pas d'avis."

Prix = Annotated[float, Field(gt=0, allow_inf_nan=False)]
Serie = Annotated[list[Prix], Field(min_length=MIN_PRIX, max_length=MAX_PRIX)]


class DemandeConseil(BaseModel):
    """Derniers cours de l'indice et des actions, du plus ancien au plus récent."""
    indice: Serie
    actions: dict[str, Serie]

    @model_validator(mode="after")
    def verifier(self):
        if not self.actions:
            raise ValueError("au moins une action est nécessaire")
        inconnues = sorted(set(self.actions) - set(P["actions"]))
        if inconnues:
            raise ValueError(f"actions inconnues : {', '.join(inconnues)}")
        if any(len(s) != len(self.indice) for s in self.actions.values()):
            raise ValueError("l'indice et toutes les actions doivent avoir le même nombre de prix")
        return self


class DemandeSimulation(DemandeConseil):
    """Historique des 12 actions et de l'indice, graine de la partie et numéro du jour à simuler."""
    graine: Annotated[int, Field(ge=0)]
    jour: Annotated[int, Field(ge=0)]
    nb_jours: Literal[1, 5] = 1

    @model_validator(mode="after")
    def verifier_univers(self):
        # les tirages se font pour toutes les séries dans un ordre fixe : toutes sont nécessaires
        manquantes = sorted(set(P["actions"]) - set(self.actions))
        if manquantes:
            raise ValueError(f"actions manquantes : {', '.join(manquantes)}")
        return self


MESSAGES = {
    "too_short": "historique trop court : au moins {min_length} prix sont nécessaires",
    "too_long": "historique trop long : au plus {max_length} prix",
    "greater_than": "les prix doivent être strictement positifs",
    "finite_number": "les prix doivent être des nombres finis",
    "float_type": "un prix doit être un nombre",
    "float_parsing": "un prix doit être un nombre",
    "missing": "champ obligatoire manquant",
    "json_invalid": "corps de requête JSON invalide",
    "greater_than_equal": "la valeur doit être positive ou nulle",
    "int_type": "un entier est attendu",
    "int_parsing": "un entier est attendu",
    "literal_error": "valeur non autorisée",
}


def erreur_en_francais(e):
    if e["type"] == "value_error":
        message = str(e["ctx"]["error"])
    else:
        message = MESSAGES.get(e["type"], "valeur invalide").format(**e.get("ctx", {}))
    champ = ".".join(str(x) for x in e["loc"] if x != "body")
    return {"champ": champ, "message": message}


def charger_modeles(dossier):
    """Conseiller (skops), règles de décision et version du registre MLflow."""
    chemin = dossier / "conseiller.skops"
    return (
        sio.load(chemin, trusted=sio.get_untrusted_types(file=chemin)),
        json.loads((dossier / "conseiller.json").read_text(encoding="utf-8")),
        json.loads((dossier / "version.json").read_text(encoding="utf-8")),
    )


def charger_generateur(dossier):
    """Modèle retenu par `evaluer_generateur` (générateur ou bootstrap) et sa version du registre."""
    retenu = json.loads((dossier / "generateur.json").read_text(encoding="utf-8"))["retenu"]
    chemin = dossier / f"{retenu}.skops"
    return (
        sio.load(chemin, trusted=sio.get_untrusted_types(file=chemin)),
        json.loads((dossier / "version_generateur.json").read_text(encoding="utf-8")),
    )


def creer_app(dossier=RACINE / "models", chemin_prix=RACINE / "data" / "brut" / "prix.csv", p=P,
              dossier_journal=RACINE / P["surveillance"]["journal"],
              chemin_backtest=RACINE / "metriques" / "backtest.json"):
    modele, regles, version = charger_modeles(Path(dossier))
    # résultats du conseiller sur le test (une seule évaluation), rappelés dans « Pourquoi ? »
    backtest = json.loads(Path(chemin_backtest).read_text(encoding="utf-8"))
    bilan = {
        "periode": backtest["periode"],
        "rendement_conseiller": backtest["conseiller"]["rendement_total"],
        "rendement_acheter_et_garder": backtest["acheter_et_garder"]["rendement_total"],
    }
    journal = Journal(dossier_journal)
    generateur, version_generateur = charger_generateur(Path(dossier))
    version = {**version, **version_generateur}
    prix_reels = pd.read_csv(chemin_prix, index_col="date").tail(p["api"]["jours_historique"])
    frequences = np.asarray(regles["frequences"])
    seuil = regles["conseiller"]["seuil"]

    app = FastAPI(title="Simulateur de bourse : API des modèles", description=AVERTISSEMENT)
    app.state.limiter = Limiter(key_func=get_remote_address, default_limits=[p["api"]["limite_debit"]])
    app.add_middleware(SlowAPIMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=p["api"]["origines_cors"],
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    @app.exception_handler(RequestValidationError)
    async def requete_invalide(request: Request, exc: RequestValidationError):
        erreurs = [erreur_en_francais(e) for e in exc.errors()]
        return JSONResponse(status_code=422, content={"detail": "requête invalide", "erreurs": erreurs})

    @app.exception_handler(RateLimitExceeded)
    # synchrone : SlowAPIMiddleware ignore les gestionnaires asynchrones
    def trop_de_requetes(request: Request, exc: RateLimitExceeded):
        return JSONResponse(status_code=429, content={"detail": "trop de requêtes, réessayez dans une minute"})

    @app.get("/health")
    def sante():
        return {"statut": "ok", "version_modeles": version}

    @app.get("/actions")
    def actions():
        """Actions du jeu et derniers cours réels : point de départ d'une partie."""
        return {
            "actions": p["actions"],
            "indice": p["indice"],
            "dates": prix_reels.index.tolist(),
            "prix": {c: prix_reels[c].round(4).tolist() for c in p["actions"] + [p["indice"]]},
            "jeu": {**p["jeu"], "frais": p["frais"], "horizon": p["horizon"]},
            "bilan_conseiller": bilan,
            "version_modeles": version,
            "avertissement": AVERTISSEMENT,
        }

    @app.post("/conseil")
    def conseil(demande: DemandeConseil):
        indice = pd.Series(demande.indice)
        noms = list(demande.actions)
        X = pd.DataFrame(
            [calculer_variables(pd.Series(demande.actions[a]), indice, p["features"]).iloc[-1] for a in noms]
        )
        if not np.isfinite(X.to_numpy()).all():
            raise HTTPException(422, "variables incalculables : les prix fournis sont trop constants")
        probas = modele.predict_proba(X)
        voyants = avis(probas, frequences, seuil)
        valeurs_shap = contributions(modele, X)
        conseils = []
        for i, a in enumerate(noms):
            v = int(voyants[i])
            conseils.append({
                "action": a,
                "voyant": "pas_d_avis" if v == PAS_D_AVIS else CLASSES[v],
                "probabilites": {CLASSES[k]: round(float(probas[i, k]), 4) for k in CLASSES},
                "frequences_de_base": {CLASSES[k]: float(frequences[k]) for k in CLASSES},
                "raisons": [SANS_AVIS] if v == PAS_D_AVIS
                else raisons(valeurs_shap[i], X.iloc[i], v, p["api"]["nb_raisons"]),
            })
        journal.ecrire("conseil", {"version_modeles": version, "predictions": [
            {"action": c["action"], "voyant": c["voyant"], "probabilites": c["probabilites"],
             "variables": X.iloc[i].round(6).to_dict()}
            for i, c in enumerate(conseils)
        ]})
        return {"conseils": conseils, "version_modeles": version, "avertissement": AVERTISSEMENT}

    @app.post("/simuler")
    def simulation(demande: DemandeSimulation):
        """Prix des `nb_jours` jours suivants. Tirage reproductible : default_rng(graine + jour)."""
        series = [demande.indice] + [demande.actions[a] for a in p["actions"]]
        nouveaux = simuler(generateur, np.array(series).T[None], [demande.graine], demande.jour, demande.nb_jours)[0]
        # rendements log générés (une ligne par jour) : surveillance du générateur, sans la graine
        derniers = np.array([s[-1] for s in series])
        rendements = np.diff(np.log(np.vstack([derniers, nouveaux])), axis=0)
        journal.ecrire("simuler", {"version_modeles": version, "rendements": [
            dict(zip([p["indice"]] + p["actions"], np.round(jour, 8).tolist())) for jour in rendements
        ]})
        return {
            "jour_suivant": demande.jour + demande.nb_jours,
            "indice": nouveaux[:, 0].tolist(),
            "actions": {a: nouveaux[:, i + 1].tolist() for i, a in enumerate(p["actions"])},
            "version_modeles": version,
            "avertissement": AVERTISSEMENT,
        }

    return app
