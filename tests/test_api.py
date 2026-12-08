import copy

import numpy as np
import pytest
from fastapi.testclient import TestClient

from api.main import creer_app
from src.parametres import lire_parametres
from src.regle import avis

P = lire_parametres()
ORIGINE = P["api"]["origines_cors"][0]
VERSIONS = {"conseiller": "test", "generateur": "test"}


def client(dossier, p=P):
    return TestClient(creer_app(dossier, dossier / "prix.csv", p, dossier.with_name(dossier.name + "_journaux")))


@pytest.fixture(scope="module")
def api(dossier_modeles):
    return client(dossier_modeles)


@pytest.fixture(scope="module")
def demande(api):
    """Partie qui démarre : les prix de /actions sont renvoyés à /conseil."""
    a = api.get("/actions").json()
    return {"indice": a["prix"][a["indice"]], "actions": {k: a["prix"][k] for k in a["actions"]}}


def test_health(api):
    r = api.get("/health")
    assert r.status_code == 200
    assert r.json() == {"statut": "ok", "version_modeles": VERSIONS}


def test_actions_donne_le_point_de_depart(api):
    a = api.get("/actions").json()
    n = P["api"]["jours_historique"]
    assert a["actions"] == P["actions"] and a["indice"] == P["indice"]
    assert len(a["dates"]) == n
    assert set(a["prix"]) == set(P["actions"]) | {P["indice"]}
    assert all(len(s) == n for s in a["prix"].values())
    assert "pas un conseil financier" in a["avertissement"]


def test_actions_donne_les_regles_du_jeu(api):
    """Étape 5 : l'app lit capital, frais et horizon de params.yaml via l'API, et le bilan du test."""
    a = api.get("/actions").json()
    assert a["jeu"]["capital"] == P["jeu"]["capital"]
    assert a["jeu"]["avance_max"] == P["jeu"]["avance_max"]
    assert a["jeu"]["decimales_quantite"] == P["jeu"]["decimales_quantite"]
    assert a["jeu"]["jours_reels_graphique"] == P["jeu"]["jours_reels_graphique"]
    assert a["jeu"]["frais"] == P["frais"] and a["jeu"]["horizon"] == P["horizon"]
    assert set(a["jeu"]["noms"]) == set(P["actions"]) | {P["indice"]}
    assert set(a["bilan_conseiller"]) == {"periode", "rendement_conseiller", "rendement_acheter_et_garder"}


def test_conseil(api, demande, modele_lineaire):
    r = api.post("/conseil", json=demande)
    assert r.status_code == 200
    corps = r.json()
    assert corps["version_modeles"] == VERSIONS
    assert [c["action"] for c in corps["conseils"]] == P["actions"]
    for c in corps["conseils"]:
        assert c["voyant"] in {"vendre", "conserver", "acheter", "pas_d_avis"}
        assert sum(c["probabilites"].values()) == pytest.approx(1, abs=1e-3)
        assert 1 <= len(c["raisons"]) <= P["api"]["nb_raisons"]
        assert all(isinstance(t, str) and t.endswith(".") for t in c["raisons"])


def test_voyant_suit_la_regle_de_decision(api, demande):
    """Le voyant renvoyé est bien celui de la règle (écart à la fréquence de base, seuil)."""
    for c in api.post("/conseil", json=demande).json()["conseils"]:
        probas = np.array([[c["probabilites"][k] for k in ("vendre", "conserver", "acheter")]])
        attendu = avis(probas, [0.25, 0.5, 0.25], 0.02)[0]
        assert c["voyant"] == {-1: "pas_d_avis", 0: "vendre", 1: "conserver", 2: "acheter"}[attendu]


def test_pas_d_avis_sans_raisons_shap(dossier_modeles, demande, tmp_path):
    """Avec un seuil inatteignable, tout est « pas d'avis » et expliqué par une phrase fixe."""
    import json
    import shutil

    for f in dossier_modeles.iterdir():
        shutil.copy(f, tmp_path)
    regles = json.loads((tmp_path / "conseiller.json").read_text(encoding="utf-8"))
    regles["conseiller"]["seuil"] = 2.0
    (tmp_path / "conseiller.json").write_text(json.dumps(regles), encoding="utf-8")
    for c in client(tmp_path).post("/conseil", json=demande).json()["conseils"]:
        assert c["voyant"] == "pas_d_avis"
        assert c["raisons"] == ["Aucune classe ne se détache assez de sa fréquence habituelle : pas d'avis."]


@pytest.mark.parametrize("modifier, message", [
    (lambda d: d.update(indice=d["indice"][:100]), "historique trop court"),
    (lambda d: d["actions"].update({"MC.PA": [-1.0] + d["actions"]["MC.PA"][1:]}), "strictement positifs"),
    (lambda d: d["actions"].update({"XYZ.PA": d["indice"]}), "actions inconnues : XYZ.PA"),
    (lambda d: d["actions"].update({"MC.PA": d["actions"]["MC.PA"][1:]}), "même nombre de prix"),
    (lambda d: d.update(actions={}), "au moins une action"),
])
def test_entrees_invalides_refusees_en_francais(api, demande, modifier, message):
    d = copy.deepcopy(demande)
    modifier(d)
    r = api.post("/conseil", json=d)
    assert r.status_code == 422
    assert r.json()["detail"] == "requête invalide"
    assert any(message in e["message"] for e in r.json()["erreurs"])


def test_limitation_de_debit(dossier_modeles):
    p = copy.deepcopy(P)
    p["api"]["limite_debit"] = "2/minute"
    c = client(dossier_modeles, p)
    assert [c.get("/health").status_code for _ in range(3)] == [200, 200, 429]
    assert c.get("/health").json()["detail"] == "trop de requêtes, réessayez dans une minute"


def test_cors_limite_aux_origines_de_l_app(api):
    entete = "access-control-allow-origin"
    preflight = {"Access-Control-Request-Method": "POST"}
    ok = api.options("/conseil", headers={"Origin": ORIGINE, **preflight})
    assert ok.headers.get(entete) == ORIGINE
    refuse = api.options("/conseil", headers={"Origin": "https://site-inconnu.example", **preflight})
    assert entete not in refuse.headers
