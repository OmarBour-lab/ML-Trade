# Avancement du projet

> Tenu à jour par Claude Code. Voir les règles dans `CLAUDE.md`, section 5.

**Dernière mise à jour :** 2026-12-07 | **Étape en cours :** 3

---

## Étape en cours

**Étape 3 : générateur**

- Où j'en suis : pas commencée. L'étape 2 est terminée et vérifiée (commit en attente de l'accord de l'utilisateur).
- Reste à faire : tout le plan de l'étape 3 ci-dessous.
- Étape 2 poussée sur GitHub (`OmarBour-lab/ML-Trade`). Premier passage de la CI : `tests` et `docker` OK, `dvc` en échec (fins de ligne, voir « Décisions ») ; correctif vérifié dans un conteneur Linux, à pousser.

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

### Étape 2 : MLflow, API, Docker, tests, CI — terminée
- [x] Tracking MLflow et registre (`conseiller`) — étape DVC `enregistrer` (`src/enregistrer.py`) : un run avec paramètres, métriques de validation / test / backtest et fichiers de métriques ; modèle inscrit au registre → « Created version '1' of model 'conseiller' » ; `models/version.json` = `{"conseiller": "1"}`.
- [x] Sauvegarde et chargement avec skops — `mlflow.sklearn.log_model(serialization_format="skops")` : les artefacts du modèle sont `model.skops`, `MLmodel`, `conda.yaml`, `python_env.yaml`, `requirements.txt`, **0 fichier `.pkl`** ; `mlflow.sklearn.load_model("models:/conseiller/1")` redonne exactement les probabilités du `.skops` du pipeline (`np.array_equal` sur la validation → True). L'API charge `models/conseiller.skops` avec skops.
- [x] API FastAPI (`api/main.py`, lancée par `uvicorn api.main:creer_app --factory`) : `/health`, `/actions` (tickers + 260 derniers jours de prix réels), `/conseil` (voyant selon la règle, probabilités, fréquences de base, 3 raisons SHAP en phrases-modèles, `version_modeles`, avertissement), validation Pydantic avec messages d'erreur en français, CORS limité aux origines Expo web, slowapi (30/minute par IP). SHAP et phrases : `src/expliquer.py`.
- [x] Tests pytest de l'API avec `TestClient` — `tests/test_api.py` (routes, règle du voyant, ⚫ sans raisons SHAP, 5 entrées invalides refusées en français, limitation de débit → 429, CORS), `tests/test_expliquer.py` (SHAP linéaire = coefficient × valeur normalisée, déterminisme, LightGBM explicable, phrases en français), `tests/test_requirements.py` ; modèle et prix synthétiques (`tests/conftest.py`), donc indépendants des données DVC.
- [x] Dockerfile (`python:3.12-slim`, `requirements-api.txt`, utilisateur non root) + `.dockerignore`.
- [x] GitHub Actions (`.github/workflows/ci.yml`) : `pytest`, `docker build`, `dvc dag` + `dvc status` sans dépendance « modified » / « new ».
- Vérification (2026-12-07) :
  - `pytest` → **39 passed** ; `dvc status` → « Data and pipelines are up to date » ; `dvc push` → « 1 file pushed ».
  - `docker build -t ml-trade-api .` → code 0 (image de 2,07 Go) ; `docker run -p 8000:8000 ml-trade-api` puis `curl localhost:8000/health` → `{"statut":"ok","version_modeles":{"conseiller":"1"}}`.
  - Sur le conteneur : `/actions` → 12 actions, 260 jours (2025-12-01 → 2026-12-07) ; `/conseil` avec ces prix → HTTP 200 en 0,10 s (8 conserver, 3 acheter, 1 pas d'avis) ; historique trop court → HTTP 422 « historique trop court : au moins 252 prix sont nécessaires » ; préflight CORS depuis `http://localhost:8081` → `access-control-allow-origin` présent.
  - Workflow CI : sur GitHub (run 47945856253), `tests` ✔ et `docker` ✔, `dvc` ✘ à cause des fins de ligne (corrigé, voir « Décisions » ; le job `dvc` rejoué dans un conteneur Linux `python:3.12` passe) ; YAML valide ; ses commandes rejouées dans un clone propre sans données ni modèles → `pytest` 39 passed, `dvc dag` code 0, contrôle `dvc status` OK ; contre-épreuve : en modifiant `src/regle.py`, le contrôle détecte « modified » et échoue.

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

**Étape 2 — API en service (image Docker, conseiller version 1 du registre MLflow)** : `/conseil` sur les 260 derniers jours réels (jusqu'au 2026-12-07) → 8 « conserver », 3 « acheter », 1 « pas d'avis », 0 « vendre », en 0,10 s pour les 12 actions. Exemple de « Pourquoi ? » (MC.PA, acheter, probabilités 16 % / 43 % / 41 %) : « Le cours est à -36,9 % de son plus haut sur 52 semaines, ce qui pousse vers « acheter ». »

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
- 2026-12-07 — **MLflow au format skops natif** (validé par l'utilisateur) : MLflow 3.18 enregistre les modèles scikit-learn en skops (`serialization_format="skops"`). Le conflit apparent entre « registre MLflow » (`projet.md`) et « jamais pickle » (`CLAUDE.md`) n'existe donc pas ; le pyfunc « models from code » envisagé d'abord n'est pas nécessaire. Suivi en base SQLite locale (`mlflow.db`, ignorée par git) ; consultation : `mlflow ui --backend-store-uri sqlite:///mlflow.db`.
- 2026-12-07 — **Nouvelle étape DVC `enregistrer`** après `backtest` (hors de la liste de `projet.md`) : elle ne réentraîne rien, enregistre le run et la version du registre, et écrit `models/version.json` lu par l'API. La promotion (alias) reste pour Prefect (étape 4). Limite : si DVC restaure l'étape depuis son cache, aucune nouvelle version n'est créée.
- 2026-12-07 — **SHAP linéaire exact** (validé par l'utilisateur) : `LinearExplainer` sur la régression logistique sous la calibration, en log-odds, sans données de fond (la moyenne vient du `StandardScaler`) ; `TreeExplainer` si un modèle FLAML est retenu un jour. Raison : exact, déterministe, < 1 ms, rien à embarquer. La calibration sigmoïde étant croissante par classe, l'ordre des raisons est le même. Les coefficients de la régression multinomiale sont centrés entre classes (somme nulle vérifiée).
- 2026-12-07 — **Raisons du voyant** : les `api.nb_raisons` = 3 variables dont la contribution SHAP vers la classe affichée est la plus forte (seulement les contributions positives, donc parfois moins de 3) ; une phrase-modèle par variable, chiffres au format français. ⚫ « pas d'avis » : probabilités + phrase fixe, sans raisons SHAP (validé par l'utilisateur).
- 2026-12-07 — **`/actions` renvoie aussi les 260 derniers jours de prix réels** (validé par l'utilisateur) : c'est le point de départ d'une partie, l'app le garde ensuite en stockage local et l'API reste sans état. `projet.md` ne précisait pas le contenu de cette route.
- 2026-12-07 — **Validation des entrées de `/conseil`** : au moins `features.annee` = 252 prix (plus longue fenêtre des variables), au plus `api.longueur_max` = 1 000, prix strictement positifs et finis, actions connues, même longueur pour toutes les séries, au moins une action. Les variables sont calculées par `src.features.calculer_variables`, le même code qu'à l'entraînement.
- 2026-12-07 — **Nouvelle section `api` et `mlflow` dans `params.yaml`** : origines CORS (`http://localhost:8081` et `:19006`, Expo web ; Expo Go sur téléphone n'envoie pas d'en-tête Origin), limite 30/minute par IP, 260 jours, longueur max, nombre de raisons ; URI de suivi et nom de l'expérience.
- 2026-12-07 — **`requirements-api.txt`** (validé par l'utilisateur) : sous-ensemble de `requirements.txt` pour l'image, mêmes versions en `==`, alignement vérifié par `tests/test_requirements.py`. LightGBM et XGBoost y sont pour pouvoir charger un conseiller FLAML s'il est retenu.
- 2026-12-07 — **L'API charge le modèle elle-même** (`charger_modeles(dossier)` dans `api/main.py`) au lieu de modifier `src/modeles.py` : `entrainer_conseiller`, `evaluer` et `backtest` dépendent de ce fichier dans DVC, et le modifier aurait relancé 23 min d'entraînement. Les tests pointent ainsi l'API vers un dossier de modèles synthétiques.
- 2026-12-07 — **CI sans données** : l'image est seulement construite (les modèles DVC ne sont pas accessibles, le remote est local). `dvc repro --dry` remplacé par `dvc dag` + `dvc status` sans « modified » ni « new » : `repro --dry` échoue sans `prix.csv` (étape `collecter` gelée), testé dans un clone propre. Écart par rapport à `projet.md` (« `dvc status` / `dvc repro --dry` »).
- 2026-12-07 — **Fins de ligne fixées par `.gitattributes`** : avec `core.autocrlf=true`, certains fichiers étaient en CRLF sous Windows et en LF dans le dépôt (`src/features.py` ressorti par git, `metriques/*.json` écrits en CRLF par Python). DVC calcule le md5 octet par octet, donc la CI Linux les voyait « modifiés ». Correctif : LF partout pour le code et les textes, octets gardés tels quels (`-text`) pour `metriques/` et `plots/` (sorties suivies par git et dépendances DVC) ; fichiers ramenés en LF (dont `projet.md`, fins de ligne seulement, contenu inchangé), puis `dvc commit -f features` pour mettre à jour le md5 de `src/features.py` (aucun réentraînement : seules les fins de ligne ont changé). Le code de l'étape 1 n'est pas modifié.
- 2026-12-07 — **Gestionnaire 429 synchrone** : `SlowAPIMiddleware` ignore les gestionnaires asynchrones et renverrait son message anglais.

## Problèmes ouverts / questions pour l'utilisateur

1. **Pas de réentraînement sur apprentissage + validation** avant la mise en service : le conseiller retenu n'a pas vu 2023 pour ses coefficients (seulement pour la calibration et le seuil). Reporté à l'étape 4 (non traité à l'étape 2 pour ne pas toucher le code de l'étape 1).
2. **Scores de validation un peu optimistes** : calibration, choix du seuil et choix du modèle utilisent tous 2023. Le test (évalué une fois) reste l'estimation honnête.
3. **Recherche FLAML courte** : avec 20 essais, le meilleur lgbm est sa configuration de départ (4 arbres). Ça n'a pas changé la décision (la baseline gagne dans les deux réglages), mais si on veut un vrai concurrent à la baseline, il faudra plus d'essais ou d'autres variables, au prix du temps.
4. **Dernier jour collecté** : yfinance peut renvoyer un cours de la séance en cours si la collecte a lieu pendant les heures de bourse. Sans effet sur l'étape 1 (les 5 derniers jours n'ont pas d'étiquette), à traiter avec Prefect (étape 4). Depuis l'étape 2, ce dernier jour est aussi le point de départ des parties (`/actions`).
5. **CI à revérifier sur GitHub** après le push du correctif des fins de ligne (le job `dvc` doit passer). `pip install -r requirements.txt` sous Linux est déjà validé (job `tests` vert).
6. **Image Docker de 2,07 Go** : probablement surtout SHAP (numba), XGBoost (bibliothèques NVIDIA sous Linux) et scikit-learn. Réductible (par ex. `xgboost-cpu`, ou retirer XGBoost / LightGBM tant que la baseline est le conseiller), au prix d'un écart avec `requirements.txt`. Pas bloquant.
7. **Pas de serveur MLflow** : registre en SQLite local, donc propre à cette machine ; l'image Docker n'en dépend pas (elle lit `models/`).
