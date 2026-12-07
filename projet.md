# Projet MLOps : simulateur de bourse avec conseiller IA

## Le concept

Un jeu de bourse. Le joueur reçoit un capital fictif de **10 000 €**. Il achète ou vend des actions, puis fait avancer le temps : un jour, ou cinq jours d'un coup.

- La partie **démarre à la dernière date de données réelles**. Les prix futurs de l'indice et des actions sont **générés par un modèle d'IA** (le générateur).
- Un **conseiller IA** affiche un **voyant** pour chaque action :
  - 🟢 Acheter : hausse de plus de 2 % à 5 jours
  - ⚪ Conserver : variation entre -2 % et +2 %
  - 🔴 Vendre : baisse de plus de 2 %
  - ⚫ Pas d'avis : le modèle n'apporte pas assez d'information

  **Règle de décision :** le voyant affiche la classe dont la **probabilité calibrée dépasse le plus sa fréquence de base** (fréquence de la classe dans les données d'entraînement). Si cet écart est sous le seuil `seuil_confiance`, le voyant est ⚫. Le seuil est choisi sur la période de validation, jamais sur le test.
- Un bouton **« Pourquoi ? »** affiche la probabilité et 2 ou 3 raisons tirées de SHAP. Elles sont rédigées à partir de phrases-modèles, sans LLM.
- En fin de partie, on compare le joueur, le conseiller et la stratégie « acheter et garder ». Les frais sont inclus dans la comparaison.

**Contraintes retenues :**
- Pas de compte, pas d'authentification, pas de base de données utilisateur.
- L'état de la partie (portefeuille, historique des prix, graine, version des modèles) reste **dans le navigateur ou sur le téléphone**, en stockage local.
- Pas de LLM ni de chatbot.
- Avertissement visible dans l'app : *simulation, pas un conseil financier*.

---

## Paramètres du jeu

| Paramètre | Valeur retenue |
|---|---|
| Univers | 12 actions liquides du CAC 40 + l'indice `^FCHI` (S&P 500 + `^GSPC` en solution de repli) |
| Historique d'entraînement | environ 15 ans, pour couvrir 2008, 2020 et 2022 |
| Pas de temps | 1 jour, avec un bouton « avancer de 5 jours » (= horizon du conseiller) |
| Capital de départ | 10 000 € |
| Frais de transaction | 0,1 % par opération, appliqués aussi au backtest |
| Prix utilisés | cours ajustés (dividendes, divisions d'actions) |

---

## Technologies retenues (une par catégorie)

| Catégorie | Technologie retenue | Rôle dans le projet |
|---|---|---|
| Langage et données | **Python, pandas, NumPy** | calcul des rendements et des indicateurs |
| Source de données | **yfinance** | historique des cours (actions + indice), figé par un instantané DVC |
| Exploration visuelle (low-code) | **Orange** | première exploration des données et des modèles, sans code (usage limité) |
| Modélisation | **scikit-learn** | baselines, pipelines, calibration, métriques |
| AutoML | **FLAML** (LightGBM / XGBoost) | recherche du meilleur modèle, léger et rapide en prédiction |
| Suivi des expériences | **MLflow** | tracking et registre des **2 modèles** : `generateur` et `conseiller` |
| Versionnement | **Git + DVC** | code avec Git ; données, pipeline et `params.yaml` avec DVC |
| Orchestration | **Prefect** | mise à jour hebdomadaire, contrôle de dérive, réentraînement, règle de validation |
| Surveillance | **Evidently** | rapport de dérive des données et des prédictions |
| Explicabilité et éthique | **SHAP + Model Card** | raisons du voyant, documentation et limites des modèles |
| Sérialisation | **skops** | sauvegarde sûre des modèles (au lieu de pickle) |
| API | **FastAPI + Uvicorn + Pydantic** | service des deux modèles, validation des entrées |
| Limitation de débit | **slowapi** | protection de l'API publique sans comptes |
| Tests | **pytest** (+ `TestClient`) | tests de l'API, des features et des modèles |
| CI/CD | **GitHub Actions** | tests, construction de l'image Docker, vérification du pipeline DVC |
| Conteneurisation | **Docker** | image de l'API, versions figées (`==`) |
| Application web et mobile | **React Native + Expo** | un seul code : QR code avec **Expo Go** sur téléphone (sans émulateur) et version **web** (`react-native-web`) |
| Stockage côté client | **AsyncStorage** (localStorage sur le web) | sauvegarde de la partie en cours |

### Écartés et pourquoi
| Technologie | Raison |
|---|---|
| H2O AutoML | JVM séparée, trop lente pour du temps réel ; FLAML suffit |
| KNIME | doublon d'Orange |
| Node-RED | doublon de Prefect pour l'orchestration |
| Flask / Django (web) | Expo couvre déjà le web, et il n'y a ni compte ni base de données à gérer |
| Flutter | ne passe pas par Expo Go |
| LIME, EBM | SHAP suffit, et il est déterministe sur les arbres |
| Fairlearn | pas de données sur des personnes, donc pas de question d'équité ici |
| Kubernetes | optionnel, seulement si le temps le permet |
| LLM / chatbot | risque d'hallucination sur un sujet financier, et coût ; remplacé par des phrases-modèles |
| Clé API / comptes | pas de comptes ; une clé embarquée dans l'app serait de toute façon visible |

---

## Les deux modèles d'IA

| | Générateur de prix | Conseiller |
|---|---|---|
| Question | « quel rendement demain ? » | « acheter, conserver ou vendre à 5 jours ? » |
| Type | régression **quantile** (LightGBM, quantiles 5 % à 95 %), puis tirage aléatoire dans la distribution prédite | **classification** à 3 classes, **calibrée** |
| Structure | 1) rendement de l'**indice** ; 2) pour chaque action : `r_action = bêta × r_indice + bruit propre`, le bruit propre étant prédit par quantiles | un modèle commun à toutes les actions |
| Variables | derniers rendements, volatilité récente (indice et bruit propre) | rendements à 1, 5 et 20 jours, écart aux moyennes mobiles à 20 et 50 jours, RSI, MACD, volatilité, distance au plus haut et au plus bas sur 52 semaines, rendement de l'indice, bêta |
| Données | historique réel | historique réel |
| Baseline | **bootstrap par blocs** des rendements historiques | **régression logistique** |
| Évaluation | réalisme des séries : kurtosis, autocorrélation des rendements en valeur absolue, test de Kolmogorov-Smirnov, stabilité de la volatilité sur des simulations de 6 à 12 mois | F1 macro, calibration (Brier, courbe de fiabilité), taux de « pas d'avis », **backtest** avec frais (rendement, drawdown, Sharpe face à « acheter et garder ») |

**Règles importantes :**
- Le conseiller **n'a jamais accès** au tirage aléatoire du générateur.
- Les variables du conseiller se calculent **uniquement à partir des prix** (actions + indice), pour fonctionner aussi sur les prix simulés.
- Découpage **temporel** (walk-forward) : jamais de mélange des dates. Un **trou de 5 jours (purge)** sépare l'entraînement du test, car les étiquettes à 5 jours se chevauchent.
- **Règle de validation** : un nouveau conseiller est refusé par Prefect s'il ne bat pas la régression logistique d'au moins `marge_validation` en F1 macro **et** s'il n'a pas un Sharpe au backtest au moins égal à celui de la baseline. Un nouveau générateur est refusé s'il est moins réaliste que le bootstrap par blocs.

### Limite connue (à écrire dans la Model Card)
Sur les prix simulés, le conseiller aura probablement **peu ou pas d'avantage** : un générateur qui ne regarde que les rendements et la volatilité récents produit des séries proches d'une marche aléatoire. La comparaison de fin de partie mesure donc en partie le comportement du générateur. Les performances « réelles » du conseiller sont celles du backtest sur données historiques.

---

## Architecture

```
 App Expo (web + Expo Go)                 API FastAPI (Docker), sans état
 ┌─────────────────────────┐             ┌──────────────────────────────┐
 │ portefeuille, prix,     │  HTTP/JSON  │ POST /simuler -> générateur  │
 │ historique, graine,     │ ──────────► │ POST /conseil -> conseiller  │
 │ version des modèles :   │ ◄────────── │        + SHAP                │
 │ stockage local          │             │ GET  /actions, /health       │
 └─────────────────────────┘             └──────────────▲───────┬───────┘
                                                        │       │ logs des
                                         modèles (skops)│       │ prédictions
                                                        │       ▼
 Prefect (hebdo) ─► collecte ─► dérive (Evidently) ─► DVC repro ─► validation ─► MLflow (registre)
```

- L'API est **sans état** : le client envoie les ~260 derniers jours de prix (actions + indice) et la graine de la partie. L'API renvoie le jour suivant ou l'avis.
- Chaque réponse contient la **version des modèles** utilisés, gardée dans l'état de la partie. Une partie en cours n'est donc pas faussée par un réentraînement.
- Le tirage est **reproductible** : `numpy.random.default_rng(graine + jour)`.
- Sécurité sans comptes : **validation Pydantic** (longueur minimale de l'historique, prix positifs, actions connues), **CORS** limité aux origines de l'app, **limitation de débit** (slowapi).
- Les prédictions sont **journalisées** (sans donnée personnelle) pour la surveillance.

## Pipeline DVC

`collecter` → `features` → `entrainer_generateur` → `entrainer_conseiller` → `evaluer` → `backtest`

Paramètres dans `params.yaml` :

```yaml
actions: [...]            # 12 actions du CAC 40
indice: "^FCHI"
periode: { debut: "2010-01-01", fin: null }
horizon: 5                # jours
seuil: 0.02               # ±2 %
seuil_confiance: [0.0, 0.02, 0.04, 0.06, 0.08, 0.10]  # écart minimal (points de probabilité) au-dessus de la fréquence de base ; valeur choisie sur la validation
purge: 5                  # jours entre entraînement et test
quantiles: [0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95]
frais: 0.001              # 0,1 %
marge_validation: 0.02    # gain minimal de F1 macro face à la baseline
```

## Orchestration (Prefect, hebdomadaire)

1. Collecter les nouvelles données (yfinance) et créer un instantané DVC.
2. Produire un rapport de dérive avec Evidently (données récentes vs entraînement, prédictions journalisées).
3. Lancer `dvc repro` pour réentraîner, évaluer et backtester.
4. Appliquer la règle de validation. Si elle passe, promouvoir les modèles dans le registre MLflow ; sinon, garder les anciens et le signaler.

## CI/CD (GitHub Actions)

À chaque push :
- `pytest` (features, API, forme des sorties des modèles) ;
- construction de l'image Docker ;
- vérification que le pipeline DVC est cohérent (`dvc status` / `dvc repro --dry`).

---

## Ordre de travail (priorités)

1. Pipeline DVC, conseiller et baseline, avec backtest.
2. MLflow, FastAPI, Docker, tests et CI.
3. Générateur avec indice et bêta, comparé au bootstrap par blocs.
4. Prefect avec la règle de validation et la surveillance.
5. Application Expo **minimale** : liste des actions avec voyants, portefeuille, bouton « Pourquoi ? ».

Le projet reste solide même si l'étape 5 est réduite au minimum.

## Limites à documenter (Model Card)

- Faible avantage attendu du conseiller sur les prix simulés (voir plus haut).
- **Biais du survivant** : les actions choisies existent encore aujourd'hui.
- yfinance n'est pas une source officielle ; les données sont figées par DVC.
- Le générateur ne modélise pas les événements rares (krachs, annonces) au-delà de ce que contient l'historique.
- Simulation à but pédagogique, **pas un conseil financier**.
