"""Mesures de réalisme des séries simulées, comparées aux rendements réels.

Pour chaque série (indice et actions) :
- kurtosis (non centrée : 3 pour une loi normale), médiane sur les trajectoires ;
- autocorrélation des |rendements| (moyenne des retards 1 à K), médiane sur les trajectoires ;
- statistique de Kolmogorov-Smirnov entre rendements simulés et réels (la p-value
  serait quasi nulle avec autant de données ; la distance seule est comparée) ;
- volatilité annualisée des mois 1-6 et 7-12 des simulations, face à celle du réel :
  elle doit rester stable, ni exploser ni s'éteindre.

Score de réalisme (plus bas = plus réaliste) : moyenne de l'écart relatif de kurtosis,
de l'écart relatif d'autocorrélation, de la statistique KS et de l'écart relatif de
volatilité (moyenne des deux semestres), chacun moyenné sur les séries.
"""
import numpy as np
from scipy.stats import kurtosis, ks_2samp


def acf_abs(x, retards):
    """Moyenne des autocorrélations de |x| aux retards 1..`retards` (sur le dernier axe)."""
    a = np.abs(x)
    a = a - a.mean(axis=-1, keepdims=True)
    variance = (a * a).sum(axis=-1)
    return np.mean([(a[..., k:] * a[..., :-k]).sum(axis=-1) / variance for k in range(1, retards + 1)], axis=0)


def ecart_relatif(simule, reel):
    return abs(simule - reel) / abs(reel)


def mesurer(simules, reels, noms, retards_acf, jours_par_an):
    """`simules` : rendements (trajectoires, jours, séries) ; `reels` : (jours, séries)."""
    moitie = simules.shape[1] // 2
    par_serie = {}
    for s, nom in enumerate(noms):
        sim, reel = simules[:, :, s], reels[:, s]
        vol_reelle = reel.std(ddof=1) * np.sqrt(jours_par_an)
        m = {
            "kurtosis_simulee": float(np.median(kurtosis(sim, axis=1, fisher=False))),
            "kurtosis_reelle": float(kurtosis(reel, fisher=False)),
            "acf_abs_simulee": float(np.median(acf_abs(sim, retards_acf))),
            "acf_abs_reelle": float(acf_abs(reel, retards_acf)),
            "ks": float(ks_2samp(sim.ravel(), reel).statistic),
            "volatilite_mois_1_6": float(np.median(sim[:, :moitie].std(axis=1, ddof=1)) * np.sqrt(jours_par_an)),
            "volatilite_mois_7_12": float(np.median(sim[:, moitie:].std(axis=1, ddof=1)) * np.sqrt(jours_par_an)),
            "volatilite_reelle": float(vol_reelle),
        }
        m["ecart_kurtosis"] = ecart_relatif(m["kurtosis_simulee"], m["kurtosis_reelle"])
        m["ecart_acf_abs"] = ecart_relatif(m["acf_abs_simulee"], m["acf_abs_reelle"])
        m["ecart_volatilite"] = (ecart_relatif(m["volatilite_mois_1_6"], vol_reelle)
                                 + ecart_relatif(m["volatilite_mois_7_12"], vol_reelle)) / 2
        par_serie[nom] = m
    resume = {c: float(np.mean([m[c] for m in par_serie.values()]))
              for c in ("ecart_kurtosis", "ecart_acf_abs", "ks", "ecart_volatilite")}
    resume["score"] = float(np.mean(list(resume.values())))
    return {"resume": resume, "par_serie": par_serie}
