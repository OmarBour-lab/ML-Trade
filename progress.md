# Avancement du projet

> Tenu à jour par Claude Code. Voir les règles dans `CLAUDE.md`, section 5.

**Dernière mise à jour :** 2026-12-07 | **Étape en cours :** 1

---

## Étape en cours

**Étape 1 : données et conseiller (baseline + backtest)**

- Où j'en suis : pas commencé (étape 0 terminée, en attente de relecture).
- Reste à faire dans l'étape : voir la liste ci-dessous.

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
- [ ] Étape DVC `collecter` (yfinance, cours ajustés, actions + indice)
- [ ] Étape DVC `features` + tests pytest des indicateurs (RSI, MACD, moyennes mobiles, bêta)
- [ ] Étiquettes à 5 jours (±2 %) et découpage walk-forward avec purge de 5 jours
- [ ] Baseline : régression logistique
- [ ] Conseiller : FLAML + calibration, seuil de confiance 0,55
- [ ] Étapes `evaluer` et `backtest` (avec frais) face à « acheter et garder »
- [ ] Export des deux CSV (entraînement / test) pour l'exploration Orange
- Vérification : `dvc repro` passe de bout en bout ; un test prouve qu'aucune date de test n'est dans l'entraînement ni dans la purge ; scores et backtest notés ici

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

(Scores, backtests et mesures de réalisme, au fur et à mesure.)

## Décisions prises en dehors de projet.md

- 2026-12-07 — **Python 3.12** dans un venv `.venv` (et non le Python 3.13 par défaut de la machine) : version la mieux supportée par l'ensemble FLAML / SHAP / Evidently / Prefect / MLflow, et image Docker `python:3.12` facile à aligner.
- 2026-12-07 — **pandas 2.3.3** au lieu de 3.x : Evidently 0.7.23 plante à l'import avec pandas 3 (`infer_dtype_from_object` retiré). Vérifié par un test d'import.
- 2026-12-07 — **Choix des 12 actions** (non listées dans `projet.md`) : MC, OR, TTE, SAN, AIR, BNP, SU, AI, RMS, CS, DG, SAF (suffixe `.PA`). Raison : grandes capitalisations très liquides, toutes cotées depuis avant 2010 donc 15 ans d'historique. Modifiable dans `params.yaml`. **Validé par l'utilisateur le 2026-12-07.**
- 2026-12-07 — **Un seul `requirements.txt`** pour tout le projet, avec uniquement les dépendances directes figées en `==` (les dépendances transitives ne sont pas figées : un `pip freeze` complet sous Windows ne serait pas installable dans l'image Docker Linux). On pourra séparer un `requirements` plus léger pour l'image de l'API à l'étape 2.
- 2026-12-07 — **Le Dockerfile de l'étape 2 utilisera Python 3.12** (demande de l'utilisateur), pour rester aligné sur le venv et les versions figées de `requirements.txt`.
- 2026-12-07 — **Remote DVC reporté** : l'utilisateur le configurera plus tard ; on travaille avec le cache DVC local en attendant.
- 2026-12-07 — **Orange n'est pas dans `requirements.txt`** : c'est une application graphique d'exploration, installée à part si besoin ; elle ne sert pas au pipeline.

## Problèmes ouverts / questions pour l'utilisateur

(Rien pour l'instant.)
