# CLAUDE.md

Behavioral guidelines to reduce common LLM coding mistakes. Merge with project-specific instructions as needed.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

## 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

## 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

## 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

## 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

---

**These guidelines are working if:** fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.

---

## 5. Instructions propres au projet

### Documents de référence
- `projet.md` : la spécification. C'est la source de vérité. **Ne la modifie pas** sans mon accord ; si un choix y semble faux ou impossible, signale-le et demande.
- `progress.md` : le suivi d'avancement. C'est toi qui le tiens à jour.

### Suivi avec progress.md
- **Au début de chaque session**, lis `progress.md` puis `projet.md` avant toute action, et reprends à l'étape en cours.
- **Une seule étape « en cours » à la fois.** Ne passe à la suivante que lorsque toutes ses vérifications sont faites.
- **À la fin de chaque étape** (et avant de t'arrêter, même au milieu d'une étape), mets à jour `progress.md` :
  - coche les tâches terminées, avec le résultat de leur vérification (commande lancée, score obtenu…) ;
  - décris où tu en es dans l'étape en cours et ce qui reste à faire dedans ;
  - ajoute dans « Décisions » tout choix fait qui n'est pas dans `projet.md`, avec sa raison ;
  - ajoute dans « Problèmes ouverts » ce qui bloque ou demande mon avis.
- Ne coche jamais une tâche dont la vérification n'a pas été faite ou a échoué.
- Après la mise à jour de fin d'étape, propose le message de commit, commite après mon accord, puis arrête-toi

### Règles techniques à ne jamais enfreindre
- Découpage **temporel** uniquement, avec une **purge de 5 jours** entre entraînement et test. Jamais de `train_test_split` aléatoire ni de validation croisée mélangée.
- Les variables du conseiller se calculent **uniquement à partir des prix** (actions + indice).
- Le conseiller n'a **jamais accès** au tirage aléatoire du générateur.
- Les paramètres viennent de `params.yaml`, pas de valeurs en dur dans le code.
- Modèles sauvegardés avec **skops**, jamais pickle ni joblib.
- Dépendances figées avec `==` dans `requirements.txt`.
- Pas de LLM ni d'appel à une API d'IA externe dans le projet.

### Ce que tu ne peux pas faire seul
Demande-moi plutôt que de contourner :
- tester l'app sur téléphone avec Expo Go ;
- créer le dépôt distant, les secrets GitHub ou un remote DVC ;
- tout ce qui demande un compte ou une clé.

### Langue
Documentation, `progress.md`, messages de commit et commentaires en **français**. Noms de variables et de fonctions en français sans accents, comme dans `projet.md` (`entrainer_conseiller`, `generateur`…).
