"""Règle de validation (projet.md), relue par Prefect sur les métriques du pipeline.

- Conseiller : un candidat FLAML n'est accepté que s'il bat la baseline (régression
  logistique) d'au moins `marge_validation` en F1 macro ET a un Sharpe de backtest au
  moins égal, en validation. La baseline retenue est acceptée (c'est la référence).
- Générateur : refusé s'il est moins réaliste que le bootstrap par blocs (score de
  réalisme plus élevé en validation). Le bootstrap retenu est accepté.

Seconde barrière, indépendante du pipeline (qui applique déjà la règle pour choisir).
"""


def valider_conseiller(validation, marge):
    """`validation` : contenu de metriques/validation.json. Renvoie (accepté, raison)."""
    retenu = validation["modele_retenu"]
    base = validation["baseline"]
    if retenu == "baseline":
        return True, "baseline (régression logistique) retenue : c'est la référence de la règle"
    candidat = next(c for c in validation["candidats_flaml"] if c["modele"] == retenu)
    f1_ok = candidat["f1_macro_regle"] >= base["f1_macro_regle"] + marge
    sharpe_ok = candidat["sharpe_backtest"] >= base["sharpe_backtest"]
    raison = (f"{retenu} : F1 macro {candidat['f1_macro_regle']:.4f} contre {base['f1_macro_regle']:.4f} "
              f"+ marge {marge} ({'ok' if f1_ok else 'insuffisant'}), Sharpe {candidat['sharpe_backtest']:.4f} "
              f"contre {base['sharpe_backtest']:.4f} ({'ok' if sharpe_ok else 'insuffisant'})")
    return f1_ok and sharpe_ok, raison


def valider_generateur(metriques):
    """`metriques` : contenu de metriques/generateur.json. Renvoie (accepté, raison)."""
    retenu = metriques["retenu"]
    if retenu == "bootstrap":
        return True, "bootstrap par blocs retenu : c'est la référence de la règle"
    g = metriques["validation"]["generateur"]["resume"]["score"]
    b = metriques["validation"]["bootstrap"]["resume"]["score"]
    return g <= b, f"score de réalisme en validation : générateur {g:.3f}, bootstrap {b:.3f} (plus bas = mieux)"
