"""Générateur de prix : quantiles LightGBM pour l'indice, puis bêta × indice + bruit propre.

Les séries ont toujours le même ordre de colonnes : l'indice (colonne 0), puis les
actions dans l'ordre de `params.yaml`. Les rendements sont logarithmiques.

Un jour de simulation :
1. rendement de l'indice tiré dans la distribution prédite par 7 quantiles ;
2. pour chaque action, bruit propre tiré de la même façon (un modèle commun aux
   12 actions), puis r_action = bêta × r_indice + bruit propre (bêta fixe par action,
   estimé sur l'apprentissage).

Le tirage du jour `jour` utilise `numpy.random.default_rng(graine + jour)` : une
même graine redonne exactement les mêmes prix. Le conseiller ne voit jamais ce tirage.
"""
import numpy as np
from lightgbm import LGBMRegressor
from numpy.lib.stride_tricks import sliding_window_view
from sklearn.base import BaseEstimator


def variables(x, retards, fenetres):
    """Variables du dernier jour de chaque historique `x` (..., T) : derniers
    rendements (le plus récent d'abord) et volatilités récentes."""
    derniers = x[..., ::-1][..., :retards]
    vols = [x[..., -w:].std(axis=-1, ddof=1)[..., None] for w in fenetres]
    return np.concatenate([derniers, *vols], axis=-1)


def tirer_quantiles(q, niveaux, u):
    """Valeur au niveau `u` de la distribution décrite par les quantiles `q` (n, K).

    Interpolation linéaire entre les quantiles ; au-delà des quantiles extrêmes,
    queue exponentielle prolongeant l'écart entre les deux derniers quantiles
    (sinon aucun mouvement ne dépasserait les quantiles 5 % et 95 %).
    """
    q = np.sort(q, axis=1)  # évite les quantiles croisés
    niveaux = np.asarray(niveaux)
    lignes = np.arange(len(u))
    j = np.clip(np.searchsorted(niveaux, u) - 1, 0, len(niveaux) - 2)
    poids = (u - niveaux[j]) / (niveaux[j + 1] - niveaux[j])
    x = q[lignes, j] + poids * (q[lignes, j + 1] - q[lignes, j])
    bas, haut = u < niveaux[0], u > niveaux[-1]
    echelle_bas = (q[:, 1] - q[:, 0]) / np.log(niveaux[1] / niveaux[0])
    echelle_haut = (q[:, -1] - q[:, -2]) / np.log((1 - niveaux[-2]) / (1 - niveaux[-1]))
    x[bas] = q[bas, 0] - echelle_bas[bas] * np.log(niveaux[0] / u[bas])
    x[haut] = q[haut, -1] + echelle_haut[haut] * np.log((1 - niveaux[-1]) / (1 - u[haut]))
    return x


def tirages_du_jour(graines, jour, nb):
    """Un nombre uniforme par série : indice puis actions, avec default_rng(graine + jour)."""
    return np.stack([np.random.default_rng(int(g) + jour).random(nb) for g in graines])


class Generateur(BaseEstimator):
    """Quantiles de l'indice et du bruit propre des actions (LightGBM)."""

    def __init__(self, quantiles=(0.05, 0.5, 0.95), retards=5, fenetres_volatilite=(5, 20, 60),
                 lightgbm=None, graine=0):
        self.quantiles = quantiles
        self.retards = retards
        self.fenetres_volatilite = fenetres_volatilite
        self.lightgbm = lightgbm
        self.graine = graine

    @property
    def historique_necessaire(self):
        """Nombre de rendements passés utilisés pour tirer un jour."""
        return max(self.retards, *self.fenetres_volatilite)

    def _variables(self, x):
        return variables(x, self.retards, self.fenetres_volatilite)

    def _quantiles(self, X, cible):
        """Un modèle LightGBM par quantile."""
        modeles = []
        for alpha in self.quantiles:
            m = LGBMRegressor(objective="quantile", alpha=alpha, random_state=self.graine,
                              deterministic=True, force_row_wise=True, verbose=-1, **(self.lightgbm or {}))
            modeles.append(m.fit(X, cible))
        return modeles

    def fit(self, rendements):
        """`rendements` : (T, 1 + nb actions), indice en colonne 0, sans valeur manquante."""
        W = self.historique_necessaire
        indice = rendements[:, 0]
        actions = rendements[:, 1:]
        self.betas_ = np.cov(actions.T, indice)[-1, :-1] / indice.var(ddof=1)
        bruit = actions - self.betas_ * indice[:, None]
        # fenêtre de W rendements finissant au jour t -> cible = rendement du jour t + 1
        fen_indice = sliding_window_view(indice, W)[:-1]
        vars_indice = self._variables(fen_indice)
        self.modeles_indice_ = self._quantiles(vars_indice, indice[W:])
        vols_indice = vars_indice[:, self.retards:]
        X_bruit, y_bruit = [], []
        for a in range(bruit.shape[1]):
            X_bruit.append(np.hstack([self._variables(sliding_window_view(bruit[:, a], W)[:-1]), vols_indice]))
            y_bruit.append(bruit[W:, a])
        self.modeles_bruit_ = self._quantiles(np.vstack(X_bruit), np.concatenate(y_bruit))
        return self

    @staticmethod
    def _predire(modeles, X):
        return np.column_stack([m.predict(X) for m in modeles])

    def tirer(self, prix, graines, jour):
        """Rendements du jour suivant (n, séries) pour n historiques de prix (n, T, séries)."""
        R = np.diff(np.log(prix[:, -(self.historique_necessaire + 1):, :]), axis=1)
        n, _, nb_series = R.shape
        u = tirages_du_jour(graines, jour, nb_series)
        vars_indice = self._variables(R[:, :, 0])
        r_indice = tirer_quantiles(self._predire(self.modeles_indice_, vars_indice), self.quantiles, u[:, 0])
        bruit_passe = (R[:, :, 1:] - self.betas_ * R[:, :, [0]]).transpose(0, 2, 1)  # (n, actions, W)
        vols_indice = np.broadcast_to(vars_indice[:, None, self.retards:], (n, nb_series - 1, len(self.fenetres_volatilite)))
        X = np.concatenate([self._variables(bruit_passe), vols_indice], axis=-1).reshape(n * (nb_series - 1), -1)
        bruit = tirer_quantiles(self._predire(self.modeles_bruit_, X), self.quantiles, u[:, 1:].ravel())
        return np.column_stack([r_indice, self.betas_ * r_indice[:, None] + bruit.reshape(n, nb_series - 1)])


class BootstrapBlocs(BaseEstimator):
    """Baseline : rejoue des blocs de jours historiques (toutes les séries à la même date,
    pour garder leurs corrélations). Le jour `jour` est le jour `jour % longueur_bloc`
    du bloc n° `jour // longueur_bloc`, dont le début est tiré avec default_rng([graine, bloc])."""

    historique_necessaire = 0

    def __init__(self, longueur_bloc=20):
        self.longueur_bloc = longueur_bloc

    def fit(self, rendements):
        self.rendements_ = np.asarray(rendements)
        return self

    def tirer(self, prix, graines, jour):
        bloc, decalage = divmod(jour, self.longueur_bloc)
        nb_debuts = len(self.rendements_) - self.longueur_bloc + 1
        debuts = np.array([np.random.default_rng([int(g), bloc]).integers(nb_debuts) for g in graines])
        return self.rendements_[debuts + decalage]


def simuler(modele, prix, graines, jour, nb_jours):
    """Prix des `nb_jours` jours suivants (n, nb_jours, séries), à partir des jours `jour`,
    `jour + 1`… Chaque jour ne dépend que des prix précédents et de graine + jour : simuler
    5 jours d'un coup donne les mêmes prix que 5 appels d'un jour."""
    prix = np.asarray(prix, dtype=float)
    nouveaux = []
    for k in range(nb_jours):
        r = modele.tirer(prix, graines, jour + k)
        suivant = prix[:, -1, :] * np.exp(r)
        nouveaux.append(suivant)
        prix = np.concatenate([prix[:, -(modele.historique_necessaire + 1):, :], suivant[:, None, :]], axis=1)
    return np.stack(nouveaux, axis=1)


def rendements_log(prix):
    """Rendements logarithmiques d'un tableau de prix (dates × séries)."""
    return np.log(prix).diff().iloc[1:]
