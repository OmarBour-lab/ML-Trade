"""Journal des prédictions : une ligne par appel, rien de personnel."""
import json
from datetime import date

import numpy as np
from fastapi.testclient import TestClient

from api.main import creer_app
from src.journal import Journal, lire_journal
from src.parametres import lire_parametres

P = lire_parametres()


def preparer(dossier_modeles, tmp_path):
    api = TestClient(creer_app(dossier_modeles, dossier_modeles / "prix.csv", P, tmp_path))
    a = api.get("/actions").json()
    demande = {"indice": a["prix"][a["indice"]], "actions": {k: a["prix"][k] for k in a["actions"]}}
    return api, demande


def lignes(dossier):
    fichiers = list(dossier.glob("predictions_*.jsonl"))
    assert len(fichiers) == 1
    return fichiers[0].read_text(encoding="utf-8").splitlines()


def test_conseil_journalise(dossier_modeles, tmp_path):
    api, demande = preparer(dossier_modeles, tmp_path)
    reponse = api.post("/conseil", json=demande).json()
    texte = lignes(tmp_path)
    assert len(texte) == 1
    ligne = json.loads(texte[0])
    assert ligne["route"] == "conseil"
    assert ligne["version_modeles"] == reponse["version_modeles"]
    assert [p["action"] for p in ligne["predictions"]] == P["actions"]
    for p, c in zip(ligne["predictions"], reponse["conseils"]):
        assert p["voyant"] == c["voyant"] and p["probabilites"] == c["probabilites"]
        assert len(p["variables"]) == 16
    # aucune donnée personnelle : ni adresse du client, ni graine
    assert "testclient" not in texte[0] and "graine" not in texte[0]


def test_simuler_journalise_les_rendements(dossier_modeles, tmp_path):
    api, demande = preparer(dossier_modeles, tmp_path)
    r = api.post("/simuler", json=dict(demande, graine=7, jour=0, nb_jours=5)).json()
    ligne = json.loads(lignes(tmp_path)[0])
    assert ligne["route"] == "simuler" and "graine" not in ligne
    assert len(ligne["rendements"]) == 5
    attendus = np.diff(np.log([demande["indice"][-1]] + r["indice"]))
    np.testing.assert_allclose([j[P["indice"]] for j in ligne["rendements"]], attendus, atol=1e-8)


def test_lire_journal_garde_les_derniers_jours(tmp_path):
    for jour in ("2026-11-30", "2026-12-02", "2026-12-08"):
        (tmp_path / f"predictions_{jour}.jsonl").write_text(json.dumps({"jour": jour}) + "\n", encoding="utf-8")
    lus = lire_journal(tmp_path, 7, aujourd_hui=date(2026, 12, 8))
    assert [l["jour"] for l in lus] == ["2026-12-02", "2026-12-08"]


def test_journal_ajoute_une_ligne_par_appel(tmp_path):
    j = Journal(tmp_path / "nouveau")
    j.ecrire("conseil", {"a": 1})
    j.ecrire("conseil", {"a": 2})
    assert [json.loads(l)["a"] for l in lignes(tmp_path / "nouveau")] == [1, 2]
