# Avancement du projet

> Tenu à jour par Claude Code. Voir les règles dans `CLAUDE.md`, section 5.

**Dernière mise à jour :** 2026-12-08 | **Étape en cours :** 5

---

## Étape en cours

**Étape 5 : application Expo (minimale)**

- Où j'en suis : pas commencée. L'étape 4 est terminée, commitée (`1741d02`) et poussée ; CI GitHub verte (run 48040150976 : `tests` ✔, `docker` ✔, `dvc` ✔). Les données restent figées à l'instantané actuel (jusqu'au 2026-12-07), par décision de l'utilisateur.
- Reste à faire : tout le plan de l'étape 5 ci-dessous.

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
  - Workflow CI : sur GitHub (run 47945856253), `tests` ✔ et `docker` ✔, `dvc` ✘ à cause des fins de ligne (corrigé, voir « Décisions ») ; après correctif, run 47946929345 : **`tests` ✔, `docker` ✔, `dvc` ✔** ; YAML valide ; ses commandes rejouées dans un clone propre sans données ni modèles → `pytest` 39 passed, `dvc dag` code 0, contrôle `dvc status` OK ; contre-épreuve : en modifiant `src/regle.py`, le contrôle détecte « modified » et échoue.

### Étape 3 : générateur — terminée
- [x] Baseline : bootstrap par blocs (`BootstrapBlocs` dans `src/generateur.py`, blocs de 20 jours, toutes les séries à la même date) — tests : blocs contigus, reproductible, 5 jours = 5 × 1 jour.
- [x] Générateur : quantiles de l'indice puis `bêta × indice + bruit propre` (`Generateur` dans `src/generateur.py`, étape DVC `entrainer_generateur`, 24 s) : 7 LightGBM quantiles pour l'indice, 7 pour le bruit (communs aux 12 actions), bêta fixe par action (0,65 RMS à 1,39 BNP), queues exponentielles au-delà de 5 % / 95 %. Tests : tirage exact aux quantiles et croissant, queues sans saut, quantiles croisés remis en ordre, bêta retrouvé (1,5 ± 0,05), relecture skops identique.
- [x] Évaluation du réalisme (étape `evaluer_generateur`, `src/realisme.py`, ~2 min) : 200 trajectoires de 252 jours depuis le dernier cours réel avant la validation (puis avant le test), comparées au réel : kurtosis, autocorrélation des |rendements| (retards 1-10), statistique KS, volatilité des mois 1-6 et 7-12. Décision en validation : **générateur retenu** (score 0,340 contre 0,950 pour le bootstrap). Tests `tests/test_realisme.py` (valeurs connues).
- [x] Enregistrement MLflow (`generateur`) et route `/simuler` — étape `enregistrer_generateur` → « Created version '1' of model 'generateur' » ; artefacts `MLmodel`, `model.skops`, `conda.yaml`, `python_env.yaml`, `requirements.txt`, **0 `.pkl`** ; `mlflow.sklearn.load_model("models:/generateur/1")` simule exactement les mêmes prix que le `.skops` du pipeline. `POST /simuler` : graine, jour, `nb_jours` (1 ou 5), historiques de l'indice et des 12 actions ; renvoie les prix, `jour_suivant`, `version_modeles` (`conseiller` + `generateur`) et l'avertissement. Tests `tests/test_simuler.py`.
- Vérification (2026-12-08) :
  - `pytest` → **60 passed** ; `dvc repro` → code 0 (seules les 3 nouvelles étapes ont tourné, conseiller non réentraîné) ; `dvc status` → « Data and pipelines are up to date » ; `dvc push` → « 4 files pushed ».
  - **Même graine → mêmes prix** sur le vrai modèle : 252 jours simulés deux fois avec la graine 42 → `np.array_equal` True ; graine 43 → prix différents.
  - Scores de réalisme comparés au bootstrap : voir « Résultats obtenus » ; deux exécutions (à la main puis `dvc repro`) donnent exactement les mêmes scores.
  - `docker build` → code 0 ; conteneur : `/health` → `{"statut":"ok","version_modeles":{"conseiller":"1","generateur":"1"}}` ; `/simuler` 5 jours → HTTP 200 en 0,08 s, deux appels identiques ; 5 appels d'un jour (prix renvoyés par le client) = 1 appel de 5 jours ; `/conseil` sur ces prix simulés → HTTP 200 ; `nb_jours=3` → 422 « valeur non autorisée » ; action manquante → 422 « actions manquantes : MC.PA ».
  - Contrôle DVC de la CI rejoué dans un clone propre (sans données ni modèles) avec les fichiers de l'étape 3 : `dvc dag` code 0, aucun « modified » / « new ».

### Étape 4 : orchestration et surveillance — terminée
- [x] Journalisation des prédictions de l'API — `src/journal.py` : une ligne JSON par appel dans `journaux/predictions_<jour UTC>.jsonl` (`surveillance.journal`), verrou pour les requêtes simultanées. `/conseil` : `version_modeles`, et par action voyant, probabilités et les 16 variables ; `/simuler` : rendements log générés (un dictionnaire par jour). Ni IP ni graine. Tests `tests/test_journal.py` (4). Conteneur avec `-v ${PWD}\journaux:/app/journaux` : 1 `/conseil` + 4 `/simuler` → 5 lignes dans `predictions_2026-12-08.jsonl`, sans IP.
- [x] Rapport de dérive Evidently — `src/derive.py` (`python -m src.derive`, ~20 s) : 3 rapports HTML `DataDriftPreset` + résumé `rapports/derive_<jour>.json` : variables du conseiller (60 derniers jours réels / apprentissage), prédictions journalisées / conseiller sur la validation, rendements simulés journalisés / 60 derniers rendements réels. Tests `tests/test_derive.py` (4) : colonne déplacée détectée, colonne stable non, sens du seuil selon la méthode, journal vide → pas de rapport.
- [x] Flux Prefect hebdomadaire — `flux/hebdomadaire.py` : `dvc unfreeze collecter` → `dvc repro collecter` → `dvc freeze collecter` (même en cas d'échec) → `dvc push collecter` → dérive → copie de `models/` dans `sauvegardes/<horodatage>/` → `dvc repro` → `dvc push` → règle (`src/validation.py`) → alias MLflow `champion` si acceptée, sinon fichiers du modèle remis en place et refus signalé → `rapports/flux_<horodatage>.json`. `--servir` : déploiement planifié ; `--sans-collecte` : instantané actuel. Tests `tests/test_flux.py` (5, commandes et MLflow simulés).
  - Exécution réelle `--sans-collecte` (2026-12-08, 18 s) → `Completed` ; `dvc repro` : rien à refaire ; décisions : conseiller (baseline) accepté, générateur accepté (0,340 contre 0,950) ; alias `champion` → `conseiller` v1 et `generateur` v1 (registre vérifié) ; `dvc status` à jour.
  - `--servir` → déploiement `mise_a_jour_hebdomadaire/hebdomadaire` créé, cron `0 8 * * 6`, fuseau `Europe/Paris`, actif (processus arrêté ensuite).
  - Collecte réelle par le flux : **non réussie et abandonnée** (décision de l'utilisateur du 2026-12-08, voir « Décisions »). Trois exécutions complètes : deux échecs de Yahoo, la troisième arrêtée volontairement pendant la collecte. À chaque fois, le comportement en échec est vérifié pour de vrai : `collecter` regelée, `prix.csv` inchangé (md5 identique à `dvc.lock`), pas de réentraînement, flux en `Failed`.
- Vérification (2026-12-08) :
  - **Conseiller volontairement moins bon refusé** : sur les vraies données de validation 2023, un conseiller qui répond toujours « conserver » (`DummyClassifier`), jugé avec `juger` comme un candidat FLAML → F1 macro (règle) **0,2386** contre 0,3152 + 0,02 et Sharpe **0,00** contre 1,32 → **refusé** (`tests/test_validation.py`, ignoré en CI faute de données). Dans le flux (`tests/test_flux.py`) : candidat refusé → anciens fichiers du conseiller remis dans `models/`, alias non promu, générateur accepté promu.
  - `pytest` → **80 passed** ; `dvc status` → « Data and pipelines are up to date » ; `docker build` → code 0.

### Étape 5 : application Expo (minimale)
- [ ] Liste des actions avec voyants et avertissement « simulation, pas un conseil financier »
- [ ] Portefeuille, achat et vente avec frais, avancer de 1 ou 5 jours
- [ ] Bouton « Pourquoi ? »
  - Demande de l'utilisateur (2026-12-08) : indiquer clairement, près des voyants et dans « Pourquoi ? », que le conseiller est **un modèle à part, entraîné sur l'historique réel, qui peut se tromper** comme un vrai conseiller financier ; rappeler ses résultats modestes sur le test. Aussi dans la Model Card (étape 6).
- [ ] Sauvegarde de la partie (AsyncStorage) et comparaison de fin de partie
- Vérification : la version web fonctionne ; test sur téléphone avec Expo Go **fait par l'utilisateur**

### Étape 6 : documentation
- [ ] Model Card des deux modèles (avec les limites listées dans `projet.md`, et le fait que le conseiller est un modèle séparé, volontairement modeste, qui peut se tromper)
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

**Étape 3 — réalisme du générateur** (`metriques/generateur.json`, 200 trajectoires de 252 jours ; écarts relatifs au réel, moyennés sur l'indice et les 12 actions ; plus bas = mieux) :

| Période | Modèle | Écart kurtosis | Écart autocorr. \|r\| | KS | Écart volatilité (mois 1-6 et 7-12) | **Score** |
|---|---|---|---|---|---|---|
| Validation 2023 (décision) | Générateur | 0,296 | 0,833 | 0,080 | 0,150 | **0,340** |
| Validation 2023 (décision) | Bootstrap par blocs | 0,376 | 2,979 | 0,085 | 0,359 | 0,950 |
| Test 2024-2026 (une fois) | Générateur | 0,480 | 1,008 | 0,064 | 0,228 | **0,445** |
| Test 2024-2026 (une fois) | Bootstrap par blocs | 0,239 | 2,991 | 0,060 | 0,222 | 0,878 |

Exemples (validation) : CAC 40 kurtosis simulée 4,41 / réelle 4,59 ; volatilité annualisée 16,0 % (mois 1-6) et 13,3 % (mois 7-12) / réelle 14,0 % : **pas d'explosion ni d'extinction de la volatilité sur un an**. BNP kurtosis 3,81 / réelle 10,11 : **les queues des actions sont trop fines** (le bruit propre ne produit pas assez de gros mouvements). Le bootstrap rejoue les crises de 2008-2022 : volatilité trop forte (20,8 % pour le CAC contre 14,0 %) et autocorrélation des |r| trop forte en 2023. Sur le test, le générateur reste meilleur au total, mais le bootstrap a une kurtosis plus juste (0,24 contre 0,48).

Exemple de partie (conteneur, graine 42) : CAC 40 8 346,75 → 8 403,6 ; 8 420,1 ; 8 377,3 ; 8 396,4 ; 8 497,7 sur 5 jours.

**Étape 4 — premier rapport de dérive** (2026-12-08, `rapports/derive_2026-12-08.json`) :

| Comparaison | Référence | Données récentes | Colonnes en dérive |
|---|---|---|---|
| Variables du conseiller | apprentissage (46 032 lignes) | 60 derniers jours réels × 12 actions (720) | 14 / 16 (87,5 %) ; seuls `rendement_1j` et `rendement_5j` stables |
| Prédictions du conseiller | validation 2023 (3 000) | 12 avis journalisés | 4 / 4 (100 %) |
| Rendements du générateur | 60 derniers jours réels | 20 jours simulés journalisés | 1 / 13 (TTE.PA) |

Lecture : 60 jours d'un seul régime de marché comparés à 15 ans de données (distance de Wasserstein normée, seuil 0,1) sortent presque toujours « en dérive » ; 12 avis sont trop peu pour conclure. Le rapport est informatif (projet.md) et ne bloque rien.

**Étape 4 — règle sur un conseiller volontairement moins bon** (validation 2023) : toujours « conserver » → F1 macro (règle) 0,2386, Sharpe 0,00, contre baseline 0,3152 et 1,32 → refusé.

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
- 2026-12-08 — **Choix de l'étape 3 validés par l'utilisateur** : (1) queues exponentielles au-delà des quantiles 5 % et 95 %, d'échelle = écart entre les deux derniers quantiles / ln(rapport des niveaux), continues aux quantiles extrêmes (couper aux bornes aurait supprimé les gros mouvements) ; (2) bêta fixe par action, estimé sur l'apprentissage (un bêta glissant recalculé sur des prix simulés dériverait au hasard) ; (3) « moins réaliste » = score plus élevé, score = moyenne de l'écart relatif de kurtosis, de l'écart relatif d'autocorrélation des |r|, de la statistique KS (pas la p-value, quasi nulle avec autant de données) et de l'écart relatif de volatilité ; (4) si le générateur est refusé, l'API sert le bootstrap (`models/generateur.json` → `retenu`) ; (5) `/simuler` exige les 12 actions et un `jour` explicite.
- 2026-12-08 — **Rendements logarithmiques** pour le générateur ; `r_action = bêta × r_indice + bruit` s'applique aux rendements log. Prix du jour suivant = prix × exp(r).
- 2026-12-08 — **Variables du générateur** : 5 derniers rendements et volatilités à 5, 20 et 60 jours (indice) ; pour le bruit propre, les mêmes calculées sur le bruit + les volatilités de l'indice. Un seul modèle de bruit pour les 12 actions (comme le conseiller). Même fonction `variables` à l'entraînement (fenêtres glissantes numpy) et en simulation : pas d'écart entre les deux.
- 2026-12-08 — **LightGBM à réglages fixes** (200 arbres, `learning_rate` 0,05, 15 feuilles, 100 exemples par feuille au moins, déterministe, 8 threads), sans recherche FLAML : `projet.md` ne prévoit pas de recherche pour le générateur, et l'entraînement reste à 24 s.
- 2026-12-08 — **Tirage** : `default_rng(graine + jour)` donne 13 nombres uniformes (indice puis actions dans l'ordre de `params.yaml`). Chaque jour ne dépend que des prix précédents et de ce tirage : 5 jours d'un coup = 5 appels d'un jour. Les prix renvoyés ne sont pas arrondis (sinon cette égalité serait perdue).
- 2026-12-08 — **Bootstrap reproductible jour par jour** : le jour `jour` est le jour `jour % 20` du bloc `jour // 20`, dont le début est tiré avec `default_rng([graine, bloc])` (et non `graine + jour`, qui ne permet pas de garder des blocs contigus).
- 2026-12-08 — **Protocole d'évaluation** : générateur et bootstrap ajustés sur l'apprentissage seulement (jusqu'au 2022-12-22, purge de 5 jours) ; simulations depuis le dernier cours réel avant la période ; décision sur la validation 2023 ; test 2024-2026 calculé dans la même étape mais jamais utilisé pour la décision. En évaluation, les graines des trajectoires sont espacées de 253 pour qu'elles ne partagent aucun tirage. Pas de réentraînement sur apprentissage + validation (comme le conseiller).
- 2026-12-08 — **Trois étapes DVC** au lieu d'une (`entrainer_generateur`, `evaluer_generateur`, `enregistrer_generateur`), indépendantes du conseiller : aucun réentraînement de 23 min. L'enregistrement est séparé de `enregistrer` pour ne pas créer de version 2 du conseiller ; pour la même raison, le nom de l'expérience MLflow (`generateur`) est dans la section `generateur` de `params.yaml`, pas dans `mlflow` (dépendance de `enregistrer`). Nouvelle section `generateur` dans `params.yaml`.
- 2026-12-08 — **MLflow** : saveur sklearn au format skops avec une classe `Generateur` (sous-classe de `BaseEstimator`) ; MLflow avertit « missing function: predict », donc pas de saveur pyfunc : le modèle se recharge avec `mlflow.sklearn.load_model` (vérifié).
- 2026-12-08 — **Code de l'étape 2 modifié** (nécessaire) : `api/main.py` (chargement du générateur, `/simuler`, versions fusionnées, messages d'erreur pour entiers et `nb_jours`), `tests/conftest.py` (générateur synthétique dans le dossier de modèles de test), `tests/test_api.py` (version attendue avec `generateur`).
- 2026-12-08 — **Écarts par rapport au plan validé** : le bootstrap est dans `src/generateur.py` (pas de `src/bootstrap.py`, il partage `simuler`) et ses tests dans `tests/test_generateur.py` ; les tests de `/simuler` sont dans `tests/test_simuler.py` et non `test_api.py`, pour avoir leur propre compteur de limitation de débit (30/minute par client de test).

- 2026-12-08 — **Décisions de l'étape 4 validées par l'utilisateur** (toutes les recommandations) : (A) Prefect relit la règle sur `metriques/validation.json` et `metriques/generateur.json` ; une baseline ou un bootstrap retenus sont acceptés (ce sont les références), un FLAML ou un générateur doivent battre leur référence ; (B) dates de découpage fixes (le réentraînement hebdomadaire ne change donc presque rien, voir problème n° 12) ; (C) refus → fichiers du modèle remis depuis `sauvegardes/<horodatage>/`, alias `champion` inchangé ; problèmes n° 7, 8, 9 : documentés dans la Model Card, sans changement de code ; n° 1 : pas de réentraînement sur apprentissage + validation ; n° 4 : flux le samedi 8 h + séance du jour retirée à la collecte ; le flux ne fait aucun commit git ; `/simuler` journalisé aussi.
- 2026-12-08 — **Règle dupliquée** : `src/validation.py` réécrit la condition déjà présente dans `src/entrainer_conseiller.py`, plutôt que de l'importer depuis ce fichier ou de le modifier (dépendance DVC : 23 min de réentraînement). Seconde barrière indépendante, voulue.
- 2026-12-08 — **`src/collecter.py` modifié (étape 1, nécessaire pour le problème n° 4)** : les lignes datées d'aujourd'hui ou après (fuseau `collecte.fuseau` = Europe/Paris, nouveau paramètre) sont retirées. L'étape étant gelée, rien n'est relancé tant que le flux ne recollecte pas.
- 2026-12-08 — **Code de l'étape 2 modifié (nécessaire)** : `api/main.py` (journal, paramètre `dossier_journal` de `creer_app`), `Dockerfile` (dossier `journaux/` accessible en écriture à l'utilisateur `api`, à monter en volume), `tests/test_api.py` et `tests/test_simuler.py` (journal des tests dans un dossier temporaire à côté des modèles synthétiques, pas dans le projet).
- 2026-12-08 — **Nouvelles sections `surveillance` et `orchestration` dans `params.yaml`** (aucune étape DVC n'en dépend) : dossier du journal, 7 jours de journal analysés, 60 jours réels récents, dossier des rapports ; cron, fuseau, alias `champion`, dossier des sauvegardes.
- 2026-12-08 — **Pas de nouvelle étape DVC** : la dérive dépend du journal (non reproductible) ; elle tourne dans le flux et seule (`python -m src.derive`). `journaux/`, `rapports/`, `sauvegardes/` ignorés par git.
- 2026-12-08 — **Rapport Evidently en anglais** (l'interface HTML d'Evidently n'est pas traduisible) ; le résumé JSON est en français.
- 2026-12-08 — **Écarts par rapport au plan validé** : (1) option `--sans-collecte` ajoutée au flux (Yahoo injoignable : elle a permis d'exécuter réellement le reste du flux et sert de secours) ; (2) `test_flux.py` appelle les fonctions des tâches sans le moteur Prefect (le profil Prefect de la machine pointe vers un serveur local `127.0.0.1:4200`, à démarrer par `prefect server start` ; la CI n'en a pas) ; (3) `dvc freeze` / `unfreeze` réécrit `dvc.yaml` avec un saut de ligne final (seul changement, gardé : le flux le reproduirait à chaque exécution).
- 2026-12-08 — **Cache yfinance remis à neuf** (même panne que le 2026-12-07, « possibly delisted » sur tous les tickers) : `cookies.db` et `tkr-tz.db` de `%LOCALAPPDATA%\py-yfinance` renommés en `*.2026-12-08.bak` (rien de supprimé, hors du projet). Yahoo a répondu une fois ensuite, puis plus du tout (délais réseau dépassés).

- 2026-12-08 — **Données figées à l'instantané actuel (décision de l'utilisateur)** : le but est un jeu simple, il n'est pas nécessaire que les cours réels soient à jour (le générateur invente de toute façon les jours suivants). On ne relance donc pas la collecte : l'historique s'arrête au 2026-12-07, les modèles ne sont pas réentraînés. Le code du flux est inchangé (collecte toujours disponible ; `--sans-collecte` pour le reste du flux) ; `projet.md` n'est pas modifié.
- 2026-12-08 — **Cause probable des pannes yfinance** : un délai réseau dépassé pendant la recherche du fuseau d'un ticker reste mémorisé dans le cache (`tkr-tz.db`), et tous les tickers passent ensuite pour « possibly delisted ». Yahoo répondait pourtant (HTTP 200 en appel direct). Cache renommé une seconde fois (`*.2026-12-08b.bak`, rien de supprimé) ; yfinance a de nouveau répondu, mais la collecte suivante est restée bloquée.

## Problèmes ouverts / questions pour l'utilisateur

1. **Pas de réentraînement sur apprentissage + validation** avant la mise en service : le conseiller retenu n'a pas vu 2023 pour ses coefficients (seulement pour la calibration et le seuil). **Décidé le 2026-12-08 : on ne le fait pas** (le modèle servi reste celui évalué une fois sur le test). À écrire dans la Model Card.
2. **Scores de validation un peu optimistes** : calibration, choix du seuil et choix du modèle utilisent tous 2023. Le test (évalué une fois) reste l'estimation honnête.
3. **Recherche FLAML courte** : avec 20 essais, le meilleur lgbm est sa configuration de départ (4 arbres). Ça n'a pas changé la décision (la baseline gagne dans les deux réglages), mais si on veut un vrai concurrent à la baseline, il faudra plus d'essais ou d'autres variables, au prix du temps.
4. **Dernier jour collecté** : **confirmé et corrigé pour l'avenir** (flux le samedi, séance du jour retirée à la collecte). Mais l'instantané actuel contient encore une ligne partielle : le 2026-12-07 a été collecté pendant la séance ; le 2026-12-08, Yahoo renvoie NaN pour ce jour sur les 13 séries. Les parties démarrent donc sur ces cours partiels jusqu'à la prochaine collecte réussie (qui relancera le pipeline, ~25 min).
5. **Image Docker de 2,07 Go** : probablement surtout SHAP (numba), XGBoost (bibliothèques NVIDIA sous Linux) et scikit-learn. Réductible (par ex. `xgboost-cpu`, ou retirer XGBoost / LightGBM tant que la baseline est le conseiller), au prix d'un écart avec `requirements.txt`. Pas bloquant.
6. **Pas de serveur MLflow** : registre en SQLite local, donc propre à cette machine ; l'image Docker n'en dépend pas (elle lit `models/`).
7. **Queues trop fines pour les actions** (étape 3) : kurtosis simulée ~3,8 contre 6 à 10 dans le réel. **Décidé le 2026-12-08 : documenté dans la Model Card (étape 6), pas de changement.**
8. **Formule `graine + jour` de `projet.md`** : deux parties de graines 42 et 43 ont les mêmes tirages décalés d'un jour. **Décidé le 2026-12-08 : formule gardée, documentée dans la Model Card.**
9. **Score de réalisme sensible aux petites valeurs** (écart relatif d'autocorrélation des |r|). **Décidé le 2026-12-08 : score gardé (le changer après avoir vu les résultats reviendrait à choisir la mesure qui arrange), documenté dans la Model Card.**
10. **Corrélations entre actions** : avec le générateur, les actions ne sont corrélées qu'à travers l'indice (bruits propres indépendants) ; le bootstrap garde toutes les corrélations. À écrire dans la Model Card (étape 6).
11. **Collecte réelle par le flux** : abandonnée, données figées (décision du 2026-12-08). Si besoin un jour : activer le venv, `prefect server start`, puis `python -m flux.hebdomadaire` (~25 min avec réentraînement) ; si « possibly delisted » revient sur tous les tickers, renommer à nouveau le cache yfinance. À noter dans la Model Card : cours réels arrêtés au 2026-12-07, dernière ligne collectée pendant la séance (problème n° 4).
12. **Réentraînement hebdomadaire presque sans effet** (choix B) : avec des dates de découpage fixes, les nouvelles données ne vont que dans le test ; les modèles ne changent que si Yahoo réajuste les cours passés. Passer à des périodes glissantes demanderait de modifier `src/decoupage.py` (étape 1) et 23 min d'entraînement par semaine.
13. **Dérive presque toujours signalée** sur les variables : 60 jours d'un régime contre 15 ans (Wasserstein normée, seuil 0,1 d'Evidently) → 14 colonnes sur 16. Pistes : comparer à la validation (1 an) plutôt qu'à l'apprentissage, ou régler les seuils. Informatif seulement, pas bloquant.
14. **Le flux ne recharge pas l'API** : après une promotion, il faut reconstruire l'image Docker (ou relancer `uvicorn`) pour servir les nouveaux modèles. Les parties en cours gardent leur `version_modeles`.
15. **Un déploiement Prefect étranger au projet** (`reentrainement-fraude/…`, work pool `pool-tp`) existe sur le serveur Prefect local de la machine : non touché.
