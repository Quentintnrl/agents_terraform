---
status: todo
---

# 001 – Commande `hello`

Spec d'exemple pour un premier test : copie ce fichier dans `specs/` d'un dépôt
de test (un petit projet Python ou Node suffit).

## Contexte
Le projet n'a pas encore de point d'entrée en ligne de commande.

## Ce qu'il faut faire
Ajouter une commande `hello` qui salue l'utilisateur.

## Critères d'acceptation
1. `hello` sans argument affiche `Hello, world!`.
2. `hello --name Quentin` affiche `Hello, Quentin!`.
3. `hello --name ""` sort avec un code non nul et un message d'erreur sur stderr.
4. La commande est documentée dans le README (une ligne d'exemple par cas).

## Hors périmètre
Pas de traduction, pas de configuration par fichier.
