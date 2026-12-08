"""Route /simuler (fichier à part : son propre client, donc sa propre limite de débit)."""
import copy

import numpy as np
import pytest
from fastapi.testclient import TestClient

from api.main import creer_app
from src.parametres import lire_parametres

P = lire_parametres()


@pytest.fixture(scope="module")
def api(dossier_modeles):
    return TestClient(creer_app(dossier_modeles, dossier_modeles / "prix.csv", P,
                                dossier_modeles.with_name(dossier_modeles.name + "_journaux")))


@pytest.fixture(scope="module")
def demande(api):
    a = api.get("/actions").json()
    return {"graine": 42, "jour": 0, "indice": a["prix"][a["indice"]],
            "actions": {k: a["prix"][k] for k in a["actions"]}}


def test_simuler_un_jour(api, demande):
    r = api.post("/simuler", json=demande)
    assert r.status_code == 200
    corps = r.json()
    assert corps["jour_suivant"] == 1
    assert len(corps["indice"]) == 1
    assert list(corps["actions"]) == P["actions"]
    assert all(len(s) == 1 and s[0] > 0 for s in corps["actions"].values())
    assert corps["version_modeles"] == {"conseiller": "test", "generateur": "test"}
    assert "pas un conseil financier" in corps["avertissement"]


def test_meme_graine_memes_prix_autre_graine_autres_prix(api, demande):
    a = api.post("/simuler", json=dict(demande, nb_jours=5)).json()
    b = api.post("/simuler", json=dict(demande, nb_jours=5)).json()
    c = api.post("/simuler", json=dict(demande, nb_jours=5, graine=7)).json()
    assert a["indice"] == b["indice"] and a["actions"] == b["actions"]
    assert a["indice"] != c["indice"]


def test_cinq_jours_egal_cinq_fois_un_jour(api, demande):
    """Le client renvoie les prix reçus : avancer de 5 jours ou 5 fois d'un jour donne la même partie."""
    d_un_coup = api.post("/simuler", json=dict(demande, nb_jours=5)).json()
    d = copy.deepcopy(demande)
    for _ in range(5):
        r = api.post("/simuler", json=d).json()
        d["indice"] = d["indice"][1:] + r["indice"]
        d["actions"] = {k: v[1:] + r["actions"][k] for k, v in d["actions"].items()}
        d["jour"] = r["jour_suivant"]
    assert d["indice"][-5:] == d_un_coup["indice"]
    assert all(d["actions"][k][-5:] == d_un_coup["actions"][k] for k in P["actions"])
    assert np.all(np.isfinite(d["indice"]))


@pytest.mark.parametrize("modifier, message", [
    (lambda d: d["actions"].pop("MC.PA"), "actions manquantes : MC.PA"),
    (lambda d: d.update(nb_jours=3), "valeur non autorisée"),
    (lambda d: d.update(graine=-1), "positive ou nulle"),
    (lambda d: d.update(jour="demain"), "un entier est attendu"),
    (lambda d: d.update(indice=d["indice"][:10]), "historique trop court"),
])
def test_entrees_invalides_refusees_en_francais(api, demande, modifier, message):
    d = copy.deepcopy(demande)
    modifier(d)
    r = api.post("/simuler", json=d)
    assert r.status_code == 422
    assert any(message in e["message"] for e in r.json()["erreurs"])
