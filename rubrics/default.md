# Rubric générique : implémentation d'une spec

Évalue le travail livré par rapport à la spec traitée (fichier dans `specs/`). Chaque critère est réussi ou échoué ; explique tout échec en une phrase actionnable.

## 1. Critères d'acceptation
- Chaque critère d'acceptation de la spec est implémenté.
- Chaque critère est couvert par au moins un test qui échouerait si le critère n'était plus respecté.

## 2. Qualité
- Les tests et linters du dépôt passent dans la sandbox.
- Le diff ne touche que ce que la spec demande (pas de refactor ni de reformatage hors sujet).
- Le code suit les conventions existantes du dépôt.

## 3. Livraison
- Une branche `agent/...` a été poussée et une PR ouverte vers la branche par défaut.
- La description de la PR fait le lien entre chaque critère d'acceptation et son test.
- Le fichier de spec est passé à `status: in-review` avec le lien de la PR (ou `status: blocked` avec une explication).
- Aucune PR n'a été mergée et la branche par défaut n'a pas été modifiée.
