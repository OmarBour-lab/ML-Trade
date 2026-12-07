# Avancement du projet

> Tenu à jour par Claude Code. Voir les règles dans `CLAUDE.md`, section 5.

**Dernière mise à jour :** 2026-12-07 | **Étape en cours :** 1

---

## Étape en cours

**Étape 1 : données et conseiller (baseline + backtest)**

- Où j'en suis : tout le pipeline est écrit, testé (16 tests verts) et branché dans DVC. **Bloqué sur une question de spécification** (voir « Problèmes ouverts ») : avec la règle de projet.md (classe la plus probable après calibration, « pas d'avis » sous 0,55), le conseiller ne dit presque jamais « acheter » ni « vendre », donc le backtest ne fait aucune opération et la règle de validation (Sharpe) n'a pas de sens.
- Reste à faire dans l'étape : appliquer la décision de l'utilisateur sur la règle de décision, améliorer le conseiller (il est aujourd'hui moins bon que la baseline sur le test), relancer `dvc repro`, noter les scores définitifs.

---

## Plan et état

Légende : `[x]` fait et vérifié · `[ ]` à faire

### Étape 0 : mise en place du dépôt
- [x] Arborescence (`src/`, `tests/`, `api/`, `app/`, `data/`), `.gitignore`, `requirements.txt` figé (21 dépendances directes en `==`)
- [x] `git init` (branche `main`) + `dvc init`, `params.yaml` repris de `projet.md`
- Vérification (2026-12-07, venv `.venv` Python 3.12.13) :
  - `pip install -r requirements.txt` → code 0 ; `pip check` → « No broken requirements found ».
  - import de toutes les bibliothèques + lecture de `params.yaml` → OK (12 actions, `^FCHI`, purge 5).
  - `dvc status` → code 0 (« no data or pipelines tracked yet », normal à ce stade).

### Étape 1 : données et conseiller (baseline + backtest) — en cours
- [x] Étape DVC `collecter` (yfinance, cours ajustés, actions + indice) — `src/collecter.py` : 5 097 jours, du 2007-01-02 au 2026-12-07, aucune valeur manquante après report de 3 jours au plus.
- [x] Étape DVC `features` + tests pytest des indicateurs (RSI, MACD, moyennes mobiles, bêta) — `src/features.py`, `tests/test_features.py` (RSI recalculé à la main, MACD, écart aux moyennes mobiles, bêta, étiquettes, absence de fuite du futur) : verts.
- [x] Étiquettes à 5 jours (±2 %) et découpage walk-forward avec purge de 5 jours — `src/decoupage.py`, `tests/test_decoupage.py` : aucune date de test dans l'entraînement ni dans la purge, exactement 5 dates de bourse d'écart, dernière étiquette d'entraînement avant le test, plis walk-forward croissants et purgés : verts. Entraînement 49 092 lignes (2007-12-24 → 2023-12-20), test 8 940 lignes (2024-01-02 → 2026-11-30).
- [x] Baseline : régression logistique (`StandardScaler` + `LogisticRegression`), sauvegardée avec skops.
- [ ] Conseiller : FLAML + calibration, seuil de confiance 0,55 — **entraîné mais pas validé** : moins bon que la baseline sur le test et presque toujours « pas d'avis » (voir « Résultats » et « Problèmes ouverts »).
- [ ] Étapes `evaluer` et `backtest` (avec frais) face à « acheter et garder » — code écrit et testé (`tests/test_backtest.py` : frais, parts égales, conserver / pas d'avis), mais résultats non exploitables tant que la règle de décision n'est pas tranchée.
- [x] Export des deux CSV (entraînement / test) pour l'exploration Orange — `data/orange/entrainement.csv` et `test.csv` (étiquette en clair).
- Vérification : `pytest` → 16 passed. Chaque étape lancée à la main (`python -m src.<étape>`) → OK, résultats ci-dessous. `dvc repro` de bout en bout → **pas encore vérifié** : le 2026-12-07 vers 18 h, Yahoo Finance ne renvoyait plus aucune donnée (« possibly delisted; no price data found » pour les 13 tickers, même sur un mois), alors que la collecte avait marché une heure plus tôt. La collecte s'arrête alors avec une erreur claire. `data/brut/prix.csv` a été supprimé par DVC avant la relance : il faudra relancer `dvc repro` quand Yahoo répondra à nouveau.

### Étape 2 : MLflow, API, Docker, tests, CI
- [ ] Tracking MLflow et registre (`conseiller`)
- [ ] Sauvegarde et chargement avec skops
- [ ] API FastAPI : `/health`, `/actions`, `/conseil` (+ SHAP et phrases-modèles), validation Pydantic, CORS, slowapi
- [ ] Tests pytest de l'API avec `TestClient`
- [ ] Dockerfile
- [ ] GitHub Actions : pytest, build Docker, vérification DVC
- Vérification : `pytest` vert ; `docker run` puis `curl /health` répond ; workflow CI valide

### Étape 3 : générateur
- [ ] Baseline : bootstrap par blocs
- [ ] Générateur : quantiles de l'indice puis `bêta × indice + bruit propre`
- [ ] Évaluation du réalisme (kurtosis, autocorrélation des |rendements|, Kolmogorov-Smirnov, simulations de 6 à 12 mois)
- [ ] Enregistrement MLflow (`generateur`) et route `/simuler` (graine reproductible, version des modèles dans la réponse)
- Vérification : même graine → mêmes prix ; mesures de réalisme comparées au bootstrap et notées ici

### Étape 4 : orchestration et surveillance
- [ ] Journalisation des prédictions de l'API
- [ ] Rapport de dérive Evidently
- [ ] Flux Prefect hebdomadaire : collecte → dérive → `dvc repro` → règle de validation → promotion MLflow
- Vérification : un conseiller volontairement moins bon est bien refusé par la règle

### Étape 5 : application Expo (minimale)
- [ ] Liste des actions avec voyants et avertissement « simulation, pas un conseil financier »
- [ ] Portefeuille, achat et vente avec frais, avancer de 1 ou 5 jours
- [ ] Bouton « Pourquoi ? »
- [ ] Sauvegarde de la partie (AsyncStorage) et comparaison de fin de partie
- Vérification : la version web fonctionne ; test sur téléphone avec Expo Go **fait par l'utilisateur**

### Étape 6 : documentation
- [ ] Model Card des deux modèles (avec les limites listées dans `projet.md`)
- [ ] README : installation, lancement, captures

---

## Résultats obtenus

**Étape 1 — résultats provisoires (période de test 2024-01-02 → 2026-11-30, règle de projet.md).**
Fréquence des classes : entraînement vendre 23,2 % / conserver 47,2 % / acheter 29,6 % ; test 22,6 % / 49,6 % / 27,9 %.

| | F1 macro (test) | Brier | Taux « pas d'avis » | F1 macro avec avis |
|---|---|---|---|---|
| Conseiller (FLAML lgbm, calibré isotonique) | 0,225 | 0,624 | 97,8 % | 0,237 |
| Baseline (régression logistique) | 0,284 | 0,623 | 70,0 % | 0,240 |

F1 macro en validation walk-forward (FLAML) : 0,371. Configuration retenue : lgbm, 527 arbres, `learning_rate` = 1,0.

Backtest (frais 0,1 %) : conseiller et baseline **0 opération** (aucun avis « acheter » au-dessus de 0,55) ; « acheter et garder » : +32,8 % (10,1 %/an), drawdown max −16,5 %, Sharpe 0,69.

Diagnostic (scripts hors pipeline) :
- après calibration, la probabilité d'« acheter » ou de « vendre » dépasse rarement 0,50 (maximum observé : 0,49 et 0,32 pour le conseiller) : avec un signal faible, les probabilités calibrées restent proches des fréquences de base, et « conserver » (≈ 47 %) gagne presque toujours ;
- sans calibration, le même LightGBM a un F1 macro test de 0,343 (au-dessus de la baseline) ; c'est la règle « classe la plus probable après calibration » qui ramène tout à « conserver » ;
- règle testée : choisir la classe dont la probabilité dépasse le plus sa fréquence de base → F1 test conseiller 0,336, baseline 0,366.

## Décisions prises en dehors de projet.md

- 2026-12-07 — **Python 3.12** dans un venv `.venv` (et non le Python 3.13 par défaut de la machine) : version la mieux supportée par l'ensemble FLAML / SHAP / Evidently / Prefect / MLflow, et image Docker `python:3.12` facile à aligner.
- 2026-12-07 — **pandas 2.3.3** au lieu de 3.x : Evidently 0.7.23 plante à l'import avec pandas 3 (`infer_dtype_from_object` retiré). Vérifié par un test d'import.
- 2026-12-07 — **Choix des 12 actions** (non listées dans `projet.md`) : MC, OR, TTE, SAN, AIR, BNP, SU, AI, RMS, CS, DG, SAF (suffixe `.PA`). Raison : grandes capitalisations très liquides, toutes cotées depuis avant 2010 donc 15 ans d'historique. Modifiable dans `params.yaml`. **Validé par l'utilisateur le 2026-12-07.**
- 2026-12-07 — **Un seul `requirements.txt`** pour tout le projet, avec uniquement les dépendances directes figées en `==` (les dépendances transitives ne sont pas figées : un `pip freeze` complet sous Windows ne serait pas installable dans l'image Docker Linux). On pourra séparer un `requirements` plus léger pour l'image de l'API à l'étape 2.
- 2026-12-07 — **Le Dockerfile de l'étape 2 utilisera Python 3.12** (demande de l'utilisateur), pour rester aligné sur le venv et les versions figées de `requirements.txt`.
- 2026-12-07 — **Remote DVC reporté** : l'utilisateur le configurera plus tard ; on travaille avec le cache DVC local en attendant.
- 2026-12-07 — **Orange n'est pas dans `requirements.txt`** : c'est une application graphique d'exploration, installée à part si besoin ; elle ne sert pas au pipeline.
- 2026-12-07 — **`periode.debut` = 2007-01-01** (au lieu de 2010) : projet.md veut couvrir 2008, et les variables sur 52 semaines demandent un an d'historique ; les premières lignes utilisables sont ainsi fin 2007. Choix laissé à Claude par l'utilisateur.
- 2026-12-07 — **Test = à partir du 2024-01-01** (`decoupage.debut_test`), environ 3 ans ; **5 plis walk-forward** à fenêtre croissante dans l'entraînement, purgés de 5 jours, pour FLAML et la calibration. Choix laissé à Claude par l'utilisateur.
- 2026-12-07 — **Nouveaux paramètres dans `params.yaml`** : `features` (fenêtres : rendements 1/5/20, MM 20/50, RSI 14, MACD 12/26/9, volatilité 20, bêta 60, 52 semaines = 252, report de 3 jours au plus), `decoupage`, `flaml` (300 s, lgbm + xgboost), `graine` = 42. Raison : aucune valeur en dur dans le code.
- 2026-12-07 — **Variables sans unité** (rendements, rapports, MACD divisé par le prix) et **pas de nom d'action en variable** : un seul modèle pour toutes les actions, qui doit marcher sur des prix simulés.
- 2026-12-07 — **pyarrow==26.0.1 ajouté** à `requirements.txt` (déjà installé comme dépendance de MLflow ; utilisé directement pour le parquet).
- 2026-12-07 — **Courbes de fiabilité et de backtest en CSV lus par `dvc plots`**, pas de matplotlib (pas de nouvelle dépendance).
- 2026-12-07 — **Backtest** : décision tous les 5 jours au cours de clôture, parts égales, pas de vente à découvert ; « conserver » et « pas d'avis » gardent la position ; frais sur chaque achat et vente ; « acheter et garder » paie les frais d'entrée, pas de frais de sortie (comme une partie évaluée en fin de jeu). Sharpe annualisé sur 252 jours, taux sans risque nul, mis à 0 si aucune position n'est prise.
- 2026-12-07 — **FLAML sans journalisation MLflow** (`mlflow_logging=False`) : MLflow est prévu à l'étape 2.

## Problèmes ouverts / questions pour l'utilisateur

1. **Règle de décision du conseiller (bloquant, touche projet.md).** Avec « classe la plus probable après calibration » et « pas d'avis si probabilité < 0,55 », le conseiller dit presque toujours « conserver » ou « pas d'avis » : le backtest ne fait aucune opération et la règle de validation sur le Sharpe ne peut pas départager les modèles. Il faut choisir une règle (voir le récapitulatif de la session du 2026-12-07).
2. **Qualité du conseiller.** Le conseiller calibré est moins bon que la baseline sur le test. Pistes de mon côté (sans changer projet.md) : calibrer sur la dernière année purgée de l'entraînement plutôt qu'en moyenne de 5 plis (les premiers plis sont petits), et borner l'espace de recherche de FLAML (`learning_rate` = 1,0 retenu).
3. **Reproductibilité de FLAML.** La recherche est limitée en temps (300 s), donc deux `dvc repro` peuvent donner deux modèles différents. Proposition : limiter par nombre d'essais (`max_iter`) plutôt que par temps.
4. **Yahoo Finance indisponible** (2026-12-07, vers 18 h) : `dvc repro` bloqué à l'étape `collecter`. Il suffit de relancer plus tard. Une fois l'instantané dans le cache DVC, un échec de collecte n'effacera plus les données (`dvc checkout` les restaure).
5. **Dernier jour collecté** : yfinance peut renvoyer un cours de la séance en cours si la collecte a lieu pendant les heures de bourse. Sans effet sur l'étape 1 (les 5 derniers jours n'ont pas d'étiquette), à traiter avec Prefect (étape 4).
