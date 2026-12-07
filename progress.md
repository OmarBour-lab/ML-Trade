# Avancement du projet

> Tenu à jour par Claude Code. Voir les règles dans `CLAUDE.md`, section 5.

**Dernière mise à jour :** 2026-12-07 | **Étape en cours :** 2

---

## Étape en cours

**Étape 2 : MLflow, API, Docker, tests, CI**

- Où j'en suis : pas commencée. L'étape 1 est terminée et vérifiée (commit de fin d'étape en attente de l'accord de l'utilisateur).
- Reste à faire : tout le plan de l'étape 2 ci-dessous.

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

### Étape 1 : données et conseiller (baseline + backtest) — terminée
- [x] Étape DVC `collecter` (yfinance, cours ajustés, actions + indice) — `src/collecter.py` : 5 097 jours, du 2007-01-02 au 2026-12-07, aucune valeur manquante après report de 3 jours au plus. Sortie en `persist: true`, 4 tentatives espacées de 60 s, étape gelée (`dvc freeze collecter`) une fois l'instantané obtenu.
- [x] Étape DVC `features` + tests pytest des indicateurs (RSI, MACD, moyennes mobiles, bêta) — `src/features.py`, `tests/test_features.py` (RSI recalculé à la main, MACD, écart aux moyennes mobiles, bêta, étiquettes, absence de fuite du futur) : verts.
- [x] Étiquettes à 5 jours (±2 %) et découpage temporel avec purge de 5 jours — `src/decoupage.py`, `tests/test_decoupage.py` : apprentissage, purge, validation, purge et test sans aucune date commune, exactement 5 dates de bourse dans chaque purge, aucune étiquette qui déborde sur la période suivante : verts.
  - apprentissage : 46 032 lignes, 2007-12-24 → 2022-12-22 ;
  - validation : 3 000 lignes, 2023-01-02 → 2023-12-20 ;
  - test : 8 940 lignes, 2024-01-02 → 2026-11-30.
- [x] Baseline : régression logistique (`StandardScaler` + `LogisticRegression`), calibrée sur la validation, sauvegardée avec skops.
- [x] Conseiller : FLAML (lgbm et xgboost, 20 essais chacun, espace borné, graine 42, 8 threads en mode déterministe) + calibration sigmoïde sur la validation, seuil choisi en validation. Règle de validation appliquée : FLAML refusé, **baseline retenue comme conseiller** (voir « Résultats »).
- [x] Étapes `evaluer` et `backtest` (avec frais) face à « acheter et garder », sur le test, une seule fois — `tests/test_backtest.py` (frais, parts égales, conserver / pas d'avis) et `tests/test_regle.py` : verts.
- [x] Export des deux CSV (entraînement / test) pour l'exploration Orange — `data/orange/entrainement.csv` (apprentissage + validation) et `test.csv` (étiquette en clair).
- [x] Remote DVC : `dvc remote add -d stockage ../dvc-stockage` puis `dvc push` → « 9 files pushed », code 0.
- [x] Reproductibilité : `dvc repro` (exécution 1, 23 min) puis `dvc repro -f --single-item entrainer_conseiller` (exécution 2, 23 min) → `metriques/validation.json` et `models/conseiller.json` identiques, probabilités du conseiller et de la baseline sur la validation identiques (`np.array_equal`). Les fichiers `.skops` diffèrent octet par octet (horodatage de l'archive zip), pas leur contenu.
- Vérification : `pytest` → 21 passed ; `dvc repro` → code 0 ; `dvc status` → « Data and pipelines are up to date » ; `dvc push` → OK.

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
  - **Attention** : l'étape `collecter` est gelée (`frozen: true`) ; le flux devra la dégeler (`dvc unfreeze collecter`) ou la forcer pour recollecter.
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

**Étape 1 — fréquences des classes** (vendre / conserver / acheter) : apprentissage 23,7 % / 46,6 % / 29,7 % ; validation 16,8 % / 55,7 % / 27,4 % ; test 22,6 % / 49,6 % / 27,9 %.

**Validation (2023) — tous les choix se font ici** (`metriques/validation.json`) :

| Modèle | Seuil retenu | F1 macro (règle) | Backtest 2023 : rendement / Sharpe / opérations |
|---|---|---|---|
| Baseline (régression logistique) | 0,04 | **0,315** | +15,7 % / 1,32 / 12 |
| FLAML lgbm (4 arbres, configuration initiale) | 0,00 | 0,282 | +14,0 % / 1,28 / 11 |
| FLAML xgboost (4 arbres) | 0,00 | 0,253 | +6,3 % / 1,03 / 9 |

Le meilleur candidat FLAML (lgbm, au F1 de la règle) a un F1 inférieur à celui de la baseline : règle de validation non satisfaite, **la baseline devient le conseiller**. C'est le fonctionnement normal de la règle, pas un échec du pipeline. (Une première exécution à 40 essais et 1 000 arbres, sur un cœur, avait donné la même décision en 2 h 15 : meilleur FLAML xgboost à 0,289.)

**Test (2024-01-02 → 2026-11-30), évalué une seule fois, aucun choix fait dessus** (`metriques/evaluation.json`, `metriques/backtest.json`) :

| | F1 macro (règle) | F1 macro brut | Brier | Pas d'avis | Avis vendre / conserver / acheter |
|---|---|---|---|---|---|
| Conseiller (= baseline) | 0,314 | 0,267 | 0,629 | 4,4 % | 0 % / 68,6 % / 27,0 % |

| Backtest test (frais 0,1 %) | Rendement total | Par an | Drawdown max | Sharpe | Opérations |
|---|---|---|---|---|---|
| Conseiller (= baseline) | +27,7 % | 8,6 % | −16,3 % | 0,64 | 12 |
| Acheter et garder | +32,8 % | 10,1 % | −16,5 % | 0,69 | 12 |

Lecture : le conseiller ne dit jamais « vendre » sur le test, n'achète que là où il voit un signal, et fait un peu moins bien qu'« acheter et garder ». Le signal tiré des seuls prix est faible, ce qui est cohérent avec les limites listées dans `projet.md`.

## Décisions prises en dehors de projet.md

- 2026-12-07 — **Python 3.12** dans un venv `.venv` (et non le Python 3.13 par défaut de la machine) : version la mieux supportée par l'ensemble FLAML / SHAP / Evidently / Prefect / MLflow, et image Docker `python:3.12` facile à aligner.
- 2026-12-07 — **pandas 2.3.3** au lieu de 3.x : Evidently 0.7.23 plante à l'import avec pandas 3 (`infer_dtype_from_object` retiré). Vérifié par un test d'import.
- 2026-12-07 — **Choix des 12 actions** (non listées dans `projet.md`) : MC, OR, TTE, SAN, AIR, BNP, SU, AI, RMS, CS, DG, SAF (suffixe `.PA`). Raison : grandes capitalisations très liquides, toutes cotées depuis avant 2010 donc 15 ans d'historique. Modifiable dans `params.yaml`. **Validé par l'utilisateur le 2026-12-07.**
- 2026-12-07 — **Un seul `requirements.txt`** pour tout le projet, avec uniquement les dépendances directes figées en `==` (les dépendances transitives ne sont pas figées : un `pip freeze` complet sous Windows ne serait pas installable dans l'image Docker Linux). On pourra séparer un `requirements` plus léger pour l'image de l'API à l'étape 2.
- 2026-12-07 — **Le Dockerfile de l'étape 2 utilisera Python 3.12** (demande de l'utilisateur), pour rester aligné sur le venv et les versions figées de `requirements.txt`.
- 2026-12-07 — **Orange n'est pas dans `requirements.txt`** : c'est une application graphique d'exploration, installée à part si besoin ; elle ne sert pas au pipeline.
- 2026-12-07 — **`periode.debut` = 2007-01-01** (au lieu de 2010) : projet.md veut couvrir 2008, et les variables sur 52 semaines demandent un an d'historique ; les premières lignes utilisables sont ainsi fin 2007. Choix laissé à Claude par l'utilisateur.
- 2026-12-07 — **Test = à partir du 2024-01-01** (`decoupage.debut_test`), environ 3 ans. Choix laissé à Claude par l'utilisateur.
- 2026-12-07 — **Règle de décision « option B » (projet.md modifié avec l'accord de l'utilisateur)** : le voyant est la classe dont la probabilité calibrée dépasse le plus sa fréquence de base (fréquences de l'apprentissage) ; ⚫ « pas d'avis » si cet écart est sous `seuil_confiance`. Raison : avec « classe la plus probable » et un seuil de 0,55, le conseiller disait « pas d'avis » ~98 % du temps et le backtest ne faisait aucune opération. `seuil_confiance` est désormais une liste de candidats (0 à 0,10) ; le seuil est choisi en validation en maximisant le F1 macro de la règle, ⚫ compté comme « conserver ».
- 2026-12-07 — **Validation = dernière année purgée avant le test (2023)** (`decoupage.debut_validation`), demandée par l'utilisateur : apprentissage | purge 5 | validation | purge 5 | test. Tous les choix (seuil, calibration, réglages FLAML, comparaison conseiller / baseline) se font en validation ; le test n'est évalué qu'une fois, à la fin. Remplace les 5 plis walk-forward initiaux. Le découpage se fait sur les dates de bourse (pas sur les lignes) pour que les 12 actions soient coupées au même jour. Test pytest dédié au non-chevauchement.
- 2026-12-07 — **FLAML borné et déterministe** : une recherche par estimateur (lgbm, xgboost), `max_iter` = 20 essais (pas de budget en temps), évaluation sur la validation (`holdout`), sans réentraînement sur tout, `seed` = `graine`, `n_jobs` = 8 (paramètre `flaml.n_jobs`) avec LightGBM en `deterministic` + `force_row_wise`. Bornes : `learning_rate` ≤ 0,1, `n_estimators` ≤ 500, `min_child_samples` ≥ 50 (lgbm). Une ligne affichée par essai. Le meilleur candidat est choisi au F1 macro de la règle en validation. Raison : la recherche limitée en temps donnait des modèles différents à chaque `dvc repro` et avait retenu `learning_rate` = 1,0.
- 2026-12-07 — **Calibration sigmoïde sur la validation** (`FrozenEstimator` + `CalibratedClassifierCV`), pour la baseline comme pour FLAML.
- 2026-12-07 — **Règle de validation** : FLAML n'est retenu que si son F1 macro (règle) ≥ F1 baseline + `marge_validation` et son Sharpe de backtest en validation ≥ celui de la baseline ; sinon la baseline est enregistrée comme conseiller (`models/conseiller.skops`), avec la raison dans `metriques/validation.json`.
- 2026-12-07 — **Nouveaux paramètres dans `params.yaml`** : `features` (fenêtres : rendements 1/5/20, MM 20/50, RSI 14, MACD 12/26/9, volatilité 20, bêta 60, 52 semaines = 252, report de 3 jours au plus), `decoupage` (début validation et test), `flaml` (essais, estimateurs, bornes), `collecte` (4 tentatives, 60 s d'attente), `graine` = 42. Raison : aucune valeur en dur dans le code.
- 2026-12-07 — **Variables sans unité** (rendements, rapports, MACD divisé par le prix) et **pas de nom d'action en variable** : un seul modèle pour toutes les actions, qui doit marcher sur des prix simulés.
- 2026-12-07 — **pyarrow==26.0.1 ajouté** à `requirements.txt` (déjà installé comme dépendance de MLflow ; utilisé directement pour le parquet).
- 2026-12-07 — **Courbes de fiabilité et de backtest en CSV lus par `dvc plots`**, pas de matplotlib (pas de nouvelle dépendance).
- 2026-12-07 — **Backtest** : décision tous les 5 jours au cours de clôture, parts égales, pas de vente à découvert ; « conserver » et « pas d'avis » gardent la position ; frais sur chaque achat et vente ; « acheter et garder » paie les frais d'entrée, pas de frais de sortie (comme une partie évaluée en fin de jeu). Sharpe annualisé sur 252 jours, taux sans risque nul, mis à 0 si aucune position n'est prise.
- 2026-12-07 — **Entraînement accéléré (demande de l'utilisateur : pas d'entraînements de 2 h en boucle)** : 40 → 20 essais par estimateur, 1 000 → 500 arbres au plus, 1 → 8 threads en mode déterministe ; ~23 min au lieu de 2 h 15. Décidé pour la durée seule, sans regarder le test ; le test a été réévalué par le pipeline et ses scores sont inchangés (la baseline reste le conseiller).
- 2026-12-07 — **FLAML sans journalisation MLflow** (`mlflow_logging=False`) : MLflow est prévu à l'étape 2.
- 2026-12-07 — **Collecte robuste** (demande de l'utilisateur) : sortie `persist: true` (un échec n'efface plus `prix.csv`), tentatives espacées, puis `dvc freeze collecter` une fois l'instantané dans le cache. yfinance 1.8.0 est déjà la dernière version : pas de changement de version.
- 2026-12-07 — **Panne Yahoo du 2026-12-07 : cause = cache yfinance corrompu**, pas Yahoo. Les fichiers `%LOCALAPPDATA%\py-yfinance\cookies.db` et `tkr-tz.db` ont été mis de côté puis supprimés (hors du projet) ; avec un cache neuf, la collecte a fonctionné. Il suffit de supprimer ces deux fichiers si l'erreur « possibly delisted » revient sur tous les tickers.
- 2026-12-07 — **Mode `python -m src.collecter --import`** : relit des réponses JSON de Yahoo enregistrées à la main dans `data/import/` (ignoré par git), même mise en forme. Prévu en secours, non utilisé au final.
- 2026-12-07 — **Remote DVC local** `stockage` = `../dvc-stockage` (par défaut), demandé par l'utilisateur.

## Problèmes ouverts / questions pour l'utilisateur

1. **Pas de réentraînement sur apprentissage + validation** avant la mise en service : le conseiller retenu n'a pas vu 2023 pour ses coefficients (seulement pour la calibration et le seuil). À décider pour l'étape 2 ou 4.
2. **Scores de validation un peu optimistes** : calibration, choix du seuil et choix du modèle utilisent tous 2023. Le test (évalué une fois) reste l'estimation honnête.
3. **Recherche FLAML courte** : avec 20 essais, le meilleur lgbm est sa configuration de départ (4 arbres). Ça n'a pas changé la décision (la baseline gagne dans les deux réglages), mais si on veut un vrai concurrent à la baseline, il faudra plus d'essais ou d'autres variables, au prix du temps.
4. **Dernier jour collecté** : yfinance peut renvoyer un cours de la séance en cours si la collecte a lieu pendant les heures de bourse. Sans effet sur l'étape 1 (les 5 derniers jours n'ont pas d'étiquette), à traiter avec Prefect (étape 4).
