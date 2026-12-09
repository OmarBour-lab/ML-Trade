# Simulateur de bourse avec conseiller IA

> ⚠️ **Simulation pédagogique : ce n'est pas un conseil financier.**

Un jeu de bourse. Vous recevez **10 000 € fictifs**, vous achetez ou vendez des actions du CAC 40, puis vous faites avancer le temps : 1 jour, 5 jours ou X jours d'un coup.

- La partie démarre sur les **derniers cours réels**. Les jours suivants sont **inventés par un modèle d'IA**, le générateur de prix.
- Un **conseiller IA** affiche un voyant pour chaque action. Il est **entraîné sur l'historique réel** et **peut se tromper** :
  - 🟢 acheter ;
  - ⚪ conserver ;
  - 🔴 vendre ;
  - ⚫ pas d'avis.
- Le bouton **« Pourquoi ? »** donne ses probabilités et 2 ou 3 raisons, calculées avec SHAP et rédigées sans LLM.
- En fin de partie, votre résultat est comparé à celui du conseiller et d'« acheter et garder », frais inclus.

Projet MLOps complet : données versionnées (DVC), deux modèles suivis dans MLflow, API FastAPI dans Docker, orchestration Prefect, surveillance Evidently, CI GitHub Actions et application **Expo**, qui tourne sur le web et sur téléphone avec Expo Go.

📄 **[Model Card des deux modèles](MODEL_CARD.md)** : données, résultats, comparaison avec d'autres modèles, limites et éthique.

## Captures

| Écran principal | « Pourquoi ? » |
|---|---|
| ![Écran principal : portefeuille, graphique des cours et voyants](docs/captures/ecran_principal.jpg) | ![Fenêtre « Pourquoi ? » : probabilités et raisons SHAP](docs/captures/pourquoi.jpg) |
| **Fin de partie** | **Sur téléphone (largeur mobile)** |
| ![Comparaison de fin de partie](docs/captures/fin_de_partie.jpg) | ![Vue mobile](docs/captures/mobile.jpg) |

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

- **API sans état.** L'app envoie les 260 derniers cours et la graine de la partie ; l'API renvoie le jour suivant ou les avis.
- **Rien sur un serveur.** Pas de compte ni de base de données : la partie reste sur l'appareil.
- **Pipeline DVC** :

  ```
  collecter → features → entrainer_generateur → entrainer_conseiller → evaluer → backtest
            → enregistrer → evaluer_generateur → enregistrer_generateur → comparer → suivre_candidats
  ```

- **Paramètres :** tous dans [`params.yaml`](params.yaml).

## Installation (Windows, PowerShell)

Prérequis : **Python 3.12**, **Node.js** (testé avec la version 24) et **Git**. **Docker** est facultatif.

```powershell
git clone https://github.com/OmarBour-lab/ML-Trade.git
```
```powershell
cd ML-Trade
```

**1. Environnement Python**

Créez le venv avec Python 3.12. Avec Python 3.12 installé depuis python.org, utilisez `py -3.12 -m venv .venv`. Avec [uv](https://docs.astral.sh/uv/), qui installe Python 3.12 si besoin :

```powershell
uv venv --python 3.12 --seed .venv
```
```powershell
.venv\Scripts\Activate.ps1
```
```powershell
pip install -r requirements.txt
```

**2. Données et modèles (DVC)**

Si vous avez accès au stockage DVC du projet, récupérez l'instantané des cours et les modèles. Ce stockage est un dossier local, `dvc-stockage`, attendu **à côté** du dossier du projet. S'il est ailleurs, indiquez son chemin une fois, sans modifier la configuration commitée :

```powershell
dvc remote modify --local stockage url C:\chemin\vers\dvc-stockage
```
```powershell
dvc pull
```

Sinon, recréez tout à partir de Yahoo Finance. Il faut dégeler l'étape de collecte, la relancer, puis tout le pipeline, soit environ 25 minutes :

```powershell
dvc unfreeze collecter; dvc repro; dvc freeze collecter
```

Les cours obtenus ne seront pas exactement ceux de l'instantané du projet (arrêté au 2026-12-07) : Yahoo réajuste parfois l'historique.

**3. Application**

```powershell
npm install --prefix app
```

## Lancement

**Pipeline** (ne relance que ce qui a changé) :

```powershell
dvc repro
```

**API**, au choix avec Python ou avec Docker :

```powershell
uvicorn api.main:creer_app --factory --host 0.0.0.0 --port 8000
```
```powershell
docker build -t ml-trade-api .; docker run -p 8000:8000 -v ${PWD}\journaux:/app/journaux ml-trade-api
```

Vérification : http://localhost:8000/health et la documentation interactive sur http://localhost:8000/docs.

**Application**, dans un second terminal :

```powershell
cd app; npx expo start
```

- **Web :** ouvrez http://localhost:8081.
- **Téléphone :**
  1. Installez **Expo Go** et connectez-vous au même Wi-Fi que le PC.
  2. Scannez le QR code affiché dans le terminal. L'app joint l'API sur l'adresse IP du PC, au port 8000.
  3. Autorisez ce port **une fois** dans le pare-feu Windows, dans un PowerShell lancé en administrateur :

```powershell
New-NetFirewallRule -DisplayName "API ML Trade" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow -Profile Private
```

**Suivi des expériences (MLflow)** :

```powershell
mlflow ui --backend-store-uri sqlite:///mlflow.db
```

**Orchestration (Prefect)** : réentraînement hebdomadaire et règle de validation. Démarrez d'abord le serveur Prefect (`prefect server start`) dans un terminal à part, puis lancez le flux :

```powershell
python -m flux.hebdomadaire --sans-collecte
```

- `--sans-collecte` garde l'instantané de données actuel ;
- sans option, le flux recollecte les cours sur Yahoo ;
- `--servir` le planifie chaque samedi à 8 h.

**Rapport de dérive (Evidently) seul** :

```powershell
python -m src.derive
```

## Tests

```powershell
pytest
```
```powershell
npm test --prefix app
```

Les tests Python (API, variables, découpage, modèles, backtest, flux…) utilisent des données synthétiques : ils passent sans les données DVC, comme dans la CI GitHub Actions. Celle-ci lance `pytest`, les tests de l'app, `docker build` et un contrôle de cohérence du pipeline DVC.

## Exploration des données (Orange)

Les données du conseiller ont été explorées dans **Orange**, l'outil d'exploration sans code. Les fichiers viennent de l'étape `features` du pipeline :
- `data/orange/entrainement.csv` : apprentissage + validation, 2007 → 2023 ;
- `data/orange/test.csv` : test, 2024 → 2026.

Le schéma est dans [`docs/orange/exploration.ows`](docs/orange/exploration.ows) et les captures dans `docs/orange/`.

![Schéma Orange : deux fichiers, cinq modèles, Test and Score, matrice de confusion, courbe ROC](docs/orange/00_schema.png)

- **Évaluation temporelle :** les modèles sont entraînés sur `entrainement.csv` et évalués sur `test.csv` (« Test on test data »). Il n'y a **pas de validation croisée**, qui mélangerait les dates.
- **Signal faible :** les variables les plus informatives (`volatilite`, `distance_plus_haut`) n'ont qu'un score d'environ 0,02 (Gain Ratio et Gini du widget Rank), et les classes se chevauchent presque entièrement (Box Plot du RSI).
- **Modèles proches du hasard** (test, 8 940 lignes) :

| Modèle Orange | AUC | Exactitude | MCC |
|---|---|---|---|
| Constant (toujours « conserver ») | 0,500 | 0,496 | 0,000 |
| **Logistic Regression** | **0,550** | 0,491 | **0,058** |
| Random Forest | 0,546 | 0,467 | **0,058** |
| Naive Bayes | 0,538 | 0,439 | 0,053 |
| Tree | 0,511 | 0,381 | 0,021 |

**Ce qu'Orange montre, sans code :**
- **La régression logistique est la meilleure**, à égalité avec Random Forest, pour un modèle bien plus simple et explicable.
- **Elle prédit presque toujours « conserver »** et ne dit « vendre » que 7 fois sur 8 940, comme le conseiller du projet.
- **L'exactitude trompe :** « Constant » obtient la meilleure exactitude sans rien savoir faire.

Les chiffres diffèrent un peu de la Model Card, parce que la régression logistique d'Orange n'est ni calibrée ni suivie de la règle du voyant. La conclusion est la même : un modèle simple et explicable vaut les modèles plus complexes.

| Test and Score | Matrice de confusion (Logistic Regression) |
|---|---|
| ![Scores des cinq modèles sur le test](docs/orange/10_test_and_score.png) | ![Matrice de confusion de la régression logistique](docs/orange/11_confusion_matrix.png) |
| **Rank (importance des variables)** | **Box Plot du RSI selon l'étiquette** |
| ![Classement des variables](docs/orange/08_rank.png) | ![RSI par classe : boîtes qui se chevauchent](docs/orange/07_box_plot_rsi.png) |

## Résultats en bref

Tous les choix sont faits sur la validation 2023. Le test (2024-01-02 → 2026-11-30) n'est évalué qu'une fois. Détails et comparaisons dans la [Model Card](MODEL_CARD.md).

| | Résultat sur le test |
|---|---|
| Conseiller (régression logistique, préférée à FLAML LightGBM et XGBoost) | F1 macro 0,314 ; backtest avec frais +27,7 % (Sharpe 0,64) |
| « Acheter et garder » | +32,8 % (Sharpe 0,69) |
| Générateur à quantiles (préféré au bootstrap par blocs et à une marche aléatoire gaussienne) | score de réalisme 0,445 (bootstrap 0,878, marche aléatoire 0,564 ; plus bas = mieux) |

**À retenir :** le signal tiré des seuls prix est faible. Le conseiller ne bat pas « acheter et garder », et un voyant tiré au hasard a même un F1 macro un peu plus élevé. Le jeu le montre honnêtement au lieu de le cacher.

## Structure du dépôt

| Dossier ou fichier | Contenu |
|---|---|
| `src/` | collecte, variables, découpage, entraînement, évaluation, backtest, comparaison, explications SHAP, dérive |
| `api/` | API FastAPI (`/actions`, `/conseil`, `/simuler`, `/health`) |
| `app/` | application Expo (React Native) : `App.js`, `src/` (règles du jeu, graphique, « Pourquoi ? »), `tests/` |
| `flux/` | flux Prefect hebdomadaire |
| `tests/` | tests pytest |
| `metriques/`, `plots/` | résultats du pipeline (suivis par git) |
| `data/`, `models/` | données et modèles (suivis par DVC) |
| `docs/captures/` | captures d'écran |
| `docs/orange/` | schéma et captures de l'exploration Orange |
| `params.yaml`, `dvc.yaml` | paramètres et pipeline |
| `projet.md`, `progress.md`, `MODEL_CARD.md` | spécification, suivi d'avancement, Model Card |

## Limites

Elles sont détaillées dans la [Model Card](MODEL_CARD.md#limites-connues-du-conseiller). En résumé :
- le conseiller a peu ou pas d'avantage sur les prix simulés ;
- biais du survivant dans le choix des actions ;
- yfinance n'est pas une source officielle, et les cours sont figés au 2026-12-07 ;
- le générateur a des queues trop fines et ne modélise pas les événements rares.

Simulation à but pédagogique, **pas un conseil financier**.
