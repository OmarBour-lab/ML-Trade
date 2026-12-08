"""Rapport de dérive Evidently sur des données synthétiques."""
import numpy as np
import pandas as pd

from src.derive import comparer, en_derive, predictions_journalisees, rendements_journalises


def test_derive_detectee_seulement_sur_la_colonne_deplacee(tmp_path):
    rng = np.random.default_rng(0)
    reference = pd.DataFrame({"stable": rng.normal(size=2000), "deplacee": rng.normal(size=2000)})
    courant = pd.DataFrame({"stable": rng.normal(size=300), "deplacee": rng.normal(2, 1, size=300)})
    r = comparer(reference, courant, "essai", tmp_path, "2026-12-08")
    assert r["statut"] == "ok"
    assert r["colonnes_en_derive"] == ["deplacee"]
    assert r["part_colonnes_en_derive"] == 0.5
    assert (tmp_path / "derive_essai_2026-12-08.html").exists()


def test_sans_donnees_recentes_pas_de_rapport(tmp_path):
    r = comparer(pd.DataFrame({"a": [1.0, 2.0]}), pd.DataFrame(), "vide", tmp_path, "2026-12-08")
    assert r["statut"] == "aucune donnée récente"
    assert not list(tmp_path.iterdir())


def test_sens_du_seuil_selon_la_methode():
    assert en_derive("K-S p_value", 0.01, 0.05) and not en_derive("K-S p_value", 0.2, 0.05)
    assert en_derive("Wasserstein distance (normed)", 0.2, 0.1)
    assert not en_derive("Wasserstein distance (normed)", 0.05, 0.1)


def test_lecture_des_lignes_journalisees():
    lignes = [
        {"route": "conseil", "predictions": [
            {"voyant": "acheter", "probabilites": {"vendre": 0.2, "conserver": 0.3, "acheter": 0.5}},
            {"voyant": "pas_d_avis", "probabilites": {"vendre": 0.3, "conserver": 0.4, "acheter": 0.3}},
        ]},
        {"route": "simuler", "rendements": [{"^FCHI": 0.01, "MC.PA": -0.02}, {"^FCHI": 0.0, "MC.PA": 0.03}]},
    ]
    p = predictions_journalisees(lignes)
    assert list(p.columns) == ["proba_vendre", "proba_conserver", "proba_acheter", "voyant"]
    assert p["voyant"].tolist() == ["acheter", "pas_d_avis"]
    assert rendements_journalises(lignes).shape == (2, 2)
    assert predictions_journalisees([]).empty and rendements_journalises([]).empty
