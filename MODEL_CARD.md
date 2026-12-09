# Model Card : simulateur de bourse avec conseiller IA

> ⚠️ **Simulation pédagogique : ce n'est pas un conseil financier.** Aucun de ces modèles ne doit servir à prendre une vraie décision d'investissement.

Ce document décrit les **deux modèles d'IA** du jeu : le **conseiller** (voyants 🟢 ⚪ 🔴 ⚫) et le **générateur de prix** (les jours futurs de la partie). Il suit le format des *Model Cards* (Mitchell et al., 2019).

- **Date :** 2026-12-08.
- **Versions décrites :** conseiller **v1** et générateur **v1** du registre MLflow (alias `champion`), tels que servis par l'API (`GET /health`).
- **Sources des chiffres :** `metriques/validation.json`, `evaluation.json`, `backtest.json`, `generateur.json` et `comparaison.json`, produits par le pipeline DVC (`dvc repro`). Ces fichiers font foi si un réentraînement change les modèles.

## Sommaire

- [Données communes aux deux modèles](#données-communes-aux-deux-modèles)
- [1. Le conseiller](#1-le-conseiller)
- [2. Le générateur de prix](#2-le-générateur-de-prix)
- [3. Technologies écartées et pourquoi](#3-technologies-écartées-et-pourquoi)
- [4. Considérations éthiques](#4-considérations-éthiques)
- [5. Mise à jour et surveillance](#5-mise-à-jour-et-surveillance)

---

## Données communes aux deux modèles

| | |
|---|---|
| Source | Yahoo Finance via `yfinance` : cours de clôture **ajustés** (dividendes, divisions d'actions) |
| Univers | indice CAC 40 (`^FCHI`) et 12 grandes actions : LVMH, L'Oréal, TotalEnergies, Sanofi, Airbus, BNP Paribas, Schneider Electric, Air Liquide, Hermès, AXA, Vinci, Safran |
| Période | du 2007-01-02 au **2026-12-07** (5 097 jours de bourse), **figée** par un instantané DVC |
| Découpage | **temporel uniquement**, jamais de mélange des dates : apprentissage (2007-12-24 → 2022-12-22) \| purge de 5 jours \| validation (2023-01-02 → 2023-12-20) \| purge de 5 jours \| test (2024-01-02 → 2026-11-30) |
| Règle d'usage | **tous les choix** (seuil, calibration, modèle retenu) se font sur la **validation 2023** ; le **test n'est évalué qu'une fois**, à la fin, sans rien choisir dessus |

La purge de 5 jours existe parce que les étiquettes du conseiller regardent 5 jours dans le futur : sans elle, les dernières étiquettes de l'apprentissage utiliseraient des cours de la validation.

---

## 1. Le conseiller

### Détails

| | |
|---|---|
| Question | « acheter, conserver ou vendre cette action, à 5 jours ? » |
| Type | classification à 3 classes, **un seul modèle pour les 12 actions** |
| Modèle retenu | **régression logistique** (`StandardScaler` + `LogisticRegression`, scikit-learn), **calibrée** (sigmoïde) sur la validation |
| Étiquette | rendement à 5 jours > +2 % → acheter ; < −2 % → vendre ; sinon conserver |
| Sortie | 3 probabilités, puis un **voyant** (règle ci-dessous) et 2 ou 3 raisons SHAP |
| Format | `models/conseiller.skops` (skops, jamais pickle) ; registre MLflow `conseiller` v1 |

**C'est un modèle à part.** Il a été entraîné sur l'**historique réel** des cours. Il ne connaît pas le générateur de prix du jeu et n'a **jamais accès à son tirage aléatoire**. Il est **volontairement simple** (c'est le plus simple des modèles essayés qui a gagné, voir plus bas). Comme un vrai conseiller financier, **il peut se tromper**, et souvent.

**Règle du voyant.** Le voyant affiche la classe dont la probabilité calibrée **dépasse le plus sa fréquence habituelle**. Ces fréquences, mesurées sur l'apprentissage, sont : vendre 23,7 %, conserver 46,6 %, acheter 29,7 %. Si cet écart est inférieur à `seuil_confiance` (0,04, choisi en validation), le voyant est ⚫ « pas d'avis ».

### Variables (16, calculées uniquement à partir des prix)

Les variables du conseiller sont toutes calculées à partir des **prix seuls** (action et indice). Elles fonctionnent donc aussi sur les prix simulés du jeu. Elles sont sans unité, et le nom de l'action n'en fait pas partie.

- **Rendements :** rendements de l'action à 1, 5 et 20 jours, et ceux de l'indice sur les mêmes durées.
- **Moyennes mobiles :** écart du cours à ses moyennes mobiles à 20 et 50 jours.
- **Momentum :** RSI à 14 jours ; MACD 12/26/9 (MACD, signal, histogramme), divisé par le prix.
- **Volatilité :** sur 20 jours.
- **Plus haut et plus bas :** distance au plus haut et au plus bas sur 52 semaines.
- **Bêta :** bêta face à l'indice, sur 60 jours.

### Usage prévu et usages à éviter

- ✅ **Usage prévu :** illustrer, dans un jeu pédagogique, ce que peut (et surtout ne peut pas) faire un modèle de prévision boursière, avec ses raisons affichées.
- ❌ **À éviter :** toute décision d'investissement réelle ; tout usage sur d'autres actions, d'autres marchés ou un autre horizon que 5 jours ; toute lecture des voyants comme une recommandation.

### Explicabilité : bouton « Pourquoi ? »

- **SHAP linéaire exact** (`LinearExplainer`) sur la régression logistique placée sous la calibration, en log-odds : il est **déterministe**, prend moins d'1 ms et ne demande aucune donnée de fond.
- **Ce qui est affiché :** les 3 variables qui poussent le plus vers la classe affichée (contributions positives seulement), chacune traduite par une **phrase-modèle** en français. Exemple : « Le cours est à -36,9 % de son plus haut sur 52 semaines, ce qui pousse vers « acheter ». »
- **Pas de LLM :** aucune phrase n'est générée par un modèle de langage, donc rien ne peut être inventé.
- **Voyant ⚫ :** l'app affiche les probabilités et une phrase fixe, sans raisons SHAP.

### Résultats

**Validation 2023.** C'est la seule période qui sert aux choix. Le seuil, la calibration et le choix du modèle y sont tous faits, donc les scores y sont un peu optimistes.

| Modèle | F1 macro (règle) | Backtest 2023 avec frais : rendement / Sharpe / opérations |
|---|---|---|
| **Régression logistique (retenue)** | **0,315** | +15,7 % / 1,32 / 12 |

**Test 2024-01-02 → 2026-11-30.** Évalué **une seule fois**, sans aucun choix fait dessus.

| Mesure | Conseiller |
|---|---|
| F1 macro de la règle (⚫ compté comme « conserver ») | 0,314 |
| F1 macro brut (classe la plus probable) | 0,267 |
| Score de Brier multiclasse (plus bas = mieux) | 0,629 |
| Taux de « pas d'avis » | 4,4 % |
| Répartition des avis : vendre / conserver / acheter | **0 %** / 68,6 % / 27,0 % |
| Backtest avec frais de 0,1 % : rendement total / par an | +27,7 % / +8,6 % |
| Drawdown maximal / Sharpe / opérations | −16,3 % / 0,64 / 12 |
| « Acheter et garder » (référence) : rendement / Sharpe | **+32,8 %** / **0,69** |

**Lecture.** Sur le test, le conseiller **ne dit jamais « vendre »**. Il fait **un peu moins bien qu'« acheter et garder »**, et ses probabilités ne sont pas meilleures que les fréquences habituelles (voir la comparaison ci-dessous). Le signal tiré des seuls prix est **faible**, ce qui est attendu pour un marché liquide.

Le backtest suit ces règles :
- **décisions :** une tous les 5 jours, au cours de clôture ;
- **capital :** 12 parts égales, une par action ;
- **avis :** « acheter » ouvre la position, « vendre » repasse en liquide, « conserver » et ⚫ ne changent rien ;
- **positions :** pas de vente à découvert ;
- **frais :** 0,1 % sur chaque achat et chaque vente ;
- **Sharpe :** annualisé sur 252 jours, taux sans risque nul.

### Comparaison avec d'autres modèles et références

Deux familles de comparaisons :
- **Modèles candidats :** la régression logistique (baseline de `projet.md`) contre deux modèles trouvés par l'AutoML **FLAML**, LightGBM et XGBoost. Chaque recherche fait 20 essais bornés et déterministes, puis le modèle est calibré sur la validation.
- **Références naïves sans apprentissage** (étape DVC `comparer`), jugées avec exactement les mêmes outils :
  - « **toujours conserver** » : ne fait jamais rien ;
  - « **hasard selon les fréquences** » : voyant tiré au hasard dans les proportions habituelles, graine fixe ;
  - « **acheter et garder** » : les 12 actions achetées au départ. « Toujours acheter » donnerait exactement la même chose.

**Validation 2023** (choix) :

| Modèle | F1 macro (règle) | Brier | Avis « vendre » | Backtest : rendement / Sharpe / drawdown / opérations |
|---|---|---|---|---|
| **Régression logistique (retenue)** | 0,315 | **0,581** | 0 % | +15,7 % / 1,32 / −7,6 % / 12 |
| FLAML LightGBM (4 arbres) | 0,282 | — | — | +14,0 % / 1,28 / −7,1 % / 11 |
| FLAML XGBoost (4 arbres) | 0,253 | — | — | +6,3 % / 1,03 / −5,9 % / 9 |
| Toujours conserver | 0,239 | 0,885 | 0 % | 0 % / 0,00 / 0 % / 0 |
| Hasard selon les fréquences | **0,331** | 1,231 | 22,7 % | +14,4 % / **1,77** / −5,7 % / 140 |
| Acheter et garder | — | — | — | **+23,6 %** / 1,54 / −7,8 % / 12 |
| *Brier en annonçant toujours les fréquences* | — | *0,599* | — | — |

**Test 2024-2026** (à titre indicatif ; les candidats FLAML n'ont pas été gardés, donc ils ne sont pas évalués ici) :

| Modèle | F1 macro (règle) | Brier | Avis « vendre » | Backtest : rendement / Sharpe / drawdown / opérations |
|---|---|---|---|---|
| **Conseiller (régression logistique)** | 0,314 | 0,629 | 0 % | +27,7 % / 0,64 / −16,3 % / 12 |
| Toujours conserver | 0,221 | 1,009 | 0 % | 0 % / 0,00 / 0 % / 0 |
| Hasard selon les fréquences | **0,335** | 1,262 | 23,4 % | +12,6 % / 0,44 / −16,1 % / 441 |
| Acheter et garder | — | — | — | **+32,8 %** / **0,69** / −16,5 % / 12 |
| *Brier en annonçant toujours les fréquences* | — | ***0,627*** | — | — |

**Ce que montrent ces tableaux, honnêtement :**

1. **Face aux autres modèles d'apprentissage, la régression logistique gagne.** Elle bat les deux modèles FLAML en F1 et en Sharpe sur la validation. La règle de validation de `projet.md` (F1 au moins +0,02 et Sharpe au moins égal à la baseline) a donc **refusé FLAML**, et la baseline est devenue le conseiller. FLAML n'a d'ailleurs gardé que de tout petits modèles (4 arbres) : il ne trouve pas de structure plus riche dans ces variables.
2. **Le « hasard » a un F1 macro légèrement plus élevé.** Le F1 macro fait la moyenne des 3 classes. Or le conseiller ne dit jamais « vendre », donc son F1 sur cette classe vaut 0. Le hasard, lui, dit « vendre » environ 23 % du temps et récupère quelques bonnes réponses. **Le F1 macro avantage donc une stratégie qui ne sait rien** : c'est une limite de cette mesure ici.
3. **Le Brier montre que le conseiller vaut à peine mieux qu'annoncer les fréquences habituelles.** Il fait mieux sur la validation (0,581 contre 0,599), mais c'est aussi la période où il a été calibré. Sur le test, il est **au même niveau** (0,629 contre 0,627). Ses probabilités n'apportent donc presque pas d'information hors échantillon.
4. **En argent, aucune stratégie active ne bat « acheter et garder » sur le test.** Le hasard, qui fait 441 opérations, perd beaucoup en frais. Le conseiller fait peu d'opérations et suit d'assez près le marché, un peu en dessous. En 2023, le hasard a eu un meilleur Sharpe que le conseiller, mais c'est de la chance sur une année : il retombe à 0,44 sur le test.

**Pourquoi garder ce conseiller malgré tout ?**
- **Règle respectée :** c'est le modèle retenu par la règle de validation fixée **avant** de voir le test. Le changer maintenant reviendrait à choisir sur le test.
- **Comportement prudent :** ses probabilités sont calibrées et il se trompe sans faire n'importe quoi. Il fait peu d'opérations, a un drawdown proche du marché et dit « pas d'avis » quand rien ne se détache.
- **Explicable :** il l'est **exactement** (SHAP linéaire, déterministe), ce qui sert le but pédagogique du jeu, le bouton « Pourquoi ? ».
- **Leçon utile :** sa faiblesse en est une. Prévoir la bourse à 5 jours avec les seuls prix est très difficile, et le jeu le montre au lieu de le cacher.

**Exploration et comparaison dans Orange.** Les données ont été explorées sans code dans Orange (distributions, importance des variables, classes qui se chevauchent). Cinq modèles classiques y ont été entraînés sur `data/orange/entrainement.csv` et évalués sur `test.csv`, sans validation croisée. Les cinq modèles :
- Constant (toujours « conserver ») ;
- régression logistique ;
- Naive Bayes ;
- arbre de décision ;
- Random Forest.

Les résultats sur le test :
- **tous sont proches du hasard** : AUC de 0,50 à 0,55, MCC d'au plus 0,06 ;
- **la régression logistique a la meilleure AUC** (0,550), à égalité avec Random Forest (0,546 ; MCC 0,058 pour les deux) ;
- **elle ne prédit « vendre » que 7 fois sur 8 940.**

Ces conclusions sont les mêmes que ci-dessus. Les chiffres diffèrent un peu, car le modèle d'Orange n'est ni calibré ni suivi de la règle du voyant. Le schéma et les captures sont dans `docs/orange/`.

### Limites connues du conseiller

- **Peu ou pas d'avantage sur les prix simulés du jeu.** Le générateur produit des séries proches d'une marche aléatoire, sauf pour la volatilité. La comparaison de fin de partie mesure donc surtout le comportement du générateur. Les performances « réelles » du conseiller sont celles du backtest historique, déjà modestes.
- **Jamais « vendre » sur le test.** Le modèle a appris que les baisses de plus de 2 % sont peu prévisibles avec ces variables.
- **Pas de réentraînement sur apprentissage + validation.** Les coefficients n'ont pas vu 2023 ; cette année n'a servi qu'à la calibration et au seuil. Le modèle servi est exactement celui évalué sur le test.
- **Scores de validation optimistes.** La calibration, le seuil et le choix du modèle utilisent tous 2023. Le test reste l'estimation honnête.
- **Recherche FLAML courte** (20 essais par estimateur, pour garder l'entraînement autour de 23 min). Une recherche plus longue avait donné la même décision, mais un concurrent plus fort n'est pas exclu.
- **Règle de validation incomplète.** Celle de `projet.md` compare le candidat à la régression logistique seulement, pas aux références naïves ni à « acheter et garder ».

---

## 2. Le générateur de prix

### Détails

| | |
|---|---|
| Question | « quel rendement demain ? » pour l'indice et les 12 actions |
| Type | **régression quantile** (LightGBM, 7 quantiles de 5 % à 95 %), puis **tirage aléatoire** dans la distribution prédite |
| Structure | 1) rendement (log) de l'**indice** ; 2) pour chaque action : `r_action = bêta × r_indice + bruit propre`, le bruit propre étant tiré de la même façon (un modèle de bruit commun aux 12 actions) |
| Bêta | fixe par action, estimé sur l'apprentissage (de 0,65 pour Hermès à 1,39 pour BNP Paribas) |
| Variables | 5 derniers rendements et volatilités à 5, 20 et 60 jours (indice) ; mêmes variables calculées sur le bruit propre + volatilités de l'indice |
| Queues | au-delà des quantiles 5 % et 95 % : queue exponentielle prolongeant les derniers quantiles (sinon aucun mouvement ne les dépasserait) |
| Réglages | LightGBM fixes, sans recherche : 200 arbres, `learning_rate` 0,05, 15 feuilles, déterministe |
| Tirage | **reproductible** : le jour `j` d'une partie de graine `g` utilise `numpy.random.default_rng(g + j)`. Même graine ⇒ mêmes prix ; 5 jours d'un coup = 5 fois un jour |
| Format | `models/generateur.skops` (skops) ; registre MLflow `generateur` v1 |

### Usage prévu et usages à éviter

- ✅ **Usage prévu :** inventer des cours plausibles pour faire avancer une partie pédagogique.
- ❌ **À éviter :** toute prévision réelle, tout calcul de risque (VaR, stress test), toute simulation de produits financiers.

### Comment le réalisme est mesuré

Le protocole :
- **Simulations :** 200 trajectoires de 252 jours (un an), parties du dernier cours réel avant la période.
- **Comparaison :** avec les rendements réels de la période, sur l'indice et les 12 actions.
- **Score :** moyenne de quatre écarts. **Plus bas = plus réaliste.**
  - écart relatif de **kurtosis** (épaisseur des queues) ;
  - écart relatif d'**autocorrélation des rendements en valeur absolue** (retards 1 à 10 : la volatilité qui se regroupe) ;
  - statistique de **Kolmogorov-Smirnov** (forme de la distribution) ;
  - écart relatif de **volatilité** sur les mois 1-6 et 7-12 (pas d'explosion ni d'extinction de la volatilité).

### Comparaison avec d'autres modèles et pourquoi ce choix

Trois modèles comparés :
- le **générateur** à quantiles ;
- le **bootstrap par blocs** (baseline de `projet.md`) : il rejoue des blocs de 20 jours réels de l'apprentissage, toutes les séries à la même date ;
- une **marche aléatoire gaussienne** (référence naïve, étape `comparer`) : rendements tirés d'une loi normale, avec la moyenne et les corrélations de l'apprentissage, sans aucune mémoire.

| Période | Modèle | Écart kurtosis | Écart autocorr. \|r\| | KS | Écart volatilité | **Score** |
|---|---|---|---|---|---|---|
| Validation 2023 (décision) | **Générateur (retenu)** | **0,296** | **0,833** | **0,080** | **0,150** | **0,340** |
| Validation 2023 (décision) | Bootstrap par blocs | 0,376 | 2,979 | 0,085 | 0,359 | 0,950 |
| Validation 2023 (décision) | Marche aléatoire gaussienne | 0,463 | 1,065 | 0,137 | 0,458 | 0,531 |
| Test 2024-2026 (une fois) | **Générateur** | 0,480 | **1,008** | 0,064 | 0,228 | **0,445** |
| Test 2024-2026 (une fois) | Bootstrap par blocs | **0,239** | 2,991 | **0,060** | **0,222** | 0,878 |
| Test 2024-2026 (une fois) | Marche aléatoire gaussienne | 0,601 | 1,251 | 0,113 | 0,289 | 0,564 |

**Pourquoi le générateur à quantiles a été préféré :**

- **Meilleur score.** Il obtient le meilleur score en validation, la seule période qui décide (0,340 contre 0,950 pour le bootstrap). La règle de `projet.md`, « refusé s'il est moins réaliste que le bootstrap », est respectée. Il reste le meilleur au total sur le test.
- **Volatilité qui se regroupe.** Il reproduit bien mieux ce phénomène (autocorrélation des |r|) que les deux autres. Le **bootstrap rejoue les crises de 2008 à 2022** : volatilité trop forte en 2023 (20,8 % par an pour le CAC 40 simulé contre 14,0 % réel) et regroupements trop marqués. La **marche aléatoire** n'a aucune mémoire de la volatilité et des queues trop fines.
- **Volatilité stable.** Sur un an simulé, pas d'explosion ni d'extinction : 16,0 % puis 13,3 % par an pour le CAC 40, contre 14,0 % réel en 2023.
- **Lien entre actions.** Le bêta relie chaque action à l'indice, ce qui garde un lien de marché crédible pendant une partie.

**Ce que le bootstrap fait mieux.** Sur le test, sa kurtosis est plus juste (0,24 contre 0,48), et sa distribution (KS) et sa volatilité y sont légèrement meilleures. Il garde aussi **toutes** les corrélations entre actions, puisqu'il rejoue de vraies journées. Ces points sont notés comme limites ci-dessous.

### Limites connues du générateur

- **Queues trop fines pour les actions.** La kurtosis simulée est d'environ 3,8, contre 6 à 10 dans le réel (par exemple 3,81 contre 10,11 pour BNP Paribas en 2023). Le bruit propre ne produit pas assez de très gros mouvements.
- **Corrélations entre actions seulement à travers l'indice.** Les bruits propres sont indépendants : deux banques ou deux valeurs du luxe ne bougent pas plus ensemble que deux actions quelconques de même bêta.
- **Pas d'événements rares** (krachs, annonces de résultats, chocs) au-delà de ce que les quantiles ont appris de l'historique.
- **Formule `graine + jour` de `projet.md`.** Deux parties de graines 42 et 43 ont les mêmes tirages, décalés d'un jour (formule gardée, documentée ici).
- **Score sensible aux petites valeurs.** L'écart relatif d'autocorrélation des |r| peut devenir grand quand la valeur réelle est petite. Le score a été gardé tel quel : le changer après avoir vu les résultats reviendrait à choisir la mesure qui arrange.
- **Proche d'une marche aléatoire pour la direction des prix.** Le générateur ne regarde que les rendements et volatilités récents : c'est voulu, mais cela prive le conseiller de tout signal exploitable dans le jeu.

---

## 3. Technologies écartées et pourquoi

| Écarté | Raison | Retenu à la place |
|---|---|---|
| H2O AutoML | JVM séparée, trop lente pour du temps réel | FLAML (LightGBM / XGBoost) |
| LIME, EBM | SHAP suffit, et il est exact et déterministe sur un modèle linéaire | SHAP |
| LLM / chatbot | risque d'hallucination sur un sujet financier, coût, dépendance à une API externe | phrases-modèles écrites à la main |
| pickle / joblib | exécution de code arbitraire au chargement | skops (format sûr) |
| Fairlearn | aucune donnée sur des personnes : pas de question d'équité entre groupes | — |
| Découpage aléatoire, validation croisée mélangée | fuite du futur vers le passé sur des séries temporelles | découpage temporel avec purge de 5 jours |
| KNIME, Node-RED, Flask/Django, Flutter, Kubernetes | doublons d'outils déjà retenus ou hors du besoin | Orange, Prefect, Expo |

---

## 4. Considérations éthiques

- **Pas un conseil financier.** L'avertissement est visible en permanence dans l'app et rappelé dans « Pourquoi ? » et dans chaque réponse de l'API. L'app dit aussi que le conseiller est un modèle à part, qui peut se tromper, et rappelle ses résultats modestes sur le test.
- **Biais du survivant.** Les 12 actions ont été choisies parce qu'elles existent encore aujourd'hui et sont parmi les plus grandes : l'historique ignore les entreprises disparues ou sorties de l'indice, ce qui embellit le passé.
- **Données.** Yahoo Finance n'est pas une source officielle. Les cours sont figés par DVC au 2026-12-07 ; la dernière ligne a été collectée **pendant la séance** et peut donc être incomplète. C'est elle qui sert de point de départ aux parties.
- **Vie privée.** Pas de compte, pas d'authentification, pas de base de données utilisateur. La partie reste sur l'appareil (stockage local). Le journal des prédictions de l'API ne contient **ni adresse IP ni graine**.
- **Pas d'IA générative.** Aucune phrase n'est produite par un LLM ; aucune API d'IA externe n'est appelée.

---

## 5. Mise à jour et surveillance

- **Flux Prefect hebdomadaire.** Il tourne le samedi à 8 h (Europe/Paris) et enchaîne : collecte, rapport de dérive (Evidently), `dvc repro`, **règle de validation**, puis promotion (alias MLflow `champion`) ou retour aux anciens modèles.
- **Règle de validation (`projet.md`).**
  - Un nouveau conseiller doit battre la régression logistique d'au moins 0,02 en F1 macro **et** avoir un Sharpe au moins égal.
  - Un nouveau générateur doit être au moins aussi réaliste que le bootstrap.
- **Partie en cours protégée.** Chaque réponse de l'API porte la version des modèles, gardée dans la partie : un réentraînement ne fausse pas une partie en cours (l'app prévient si la version change).
- **Limites actuelles.**
  - Les données sont figées (collecte arrêtée au 2026-12-07) ; avec des dates de découpage fixes, un réentraînement ne changerait presque rien.
  - Le rapport de dérive signale presque toujours une dérive : 60 jours d'un seul régime de marché sont comparés à 15 ans d'apprentissage.
  - Après une promotion, il faut relancer l'API pour servir les nouveaux modèles.
