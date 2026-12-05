# agent-lab

Labo perso pour tester le provider Terraform d'Anthropic (`anthropics/anthropic`, bêta) avec des **pipelines de dev spec-driven** sur Claude Managed Agents, et un **garde-crédits** qui adapte les agents au crédit restant.

> Facturation : Managed Agents passe par l'**API** (tokens + 0,08 $/h de session), pas par l'abonnement Claude.

## Ce que ça déploie

| Fichier | Rôle |
|---|---|
| `terraform/main.tf` | Sandbox (réseau limité : GitHub, registres de paquets, MCP), vault avec le token GitHub, agent `spec-coder`, et un déploiement nocturne par projet de `nightly_projects` |
| `prompts/spec-coder.md` | Instructions de l'agent : spec → branche `agent/...` → tests → PR, sans jamais merger |
| `rubrics/default.md` | Critère de « fait » évalué par un grader à contexte séparé (outcome, 3 itérations max) |
| `scripts/credit_guard.py` | Calcule le crédit restant → palier ; met en pause / relance les déploiements nocturnes |
| `scripts/run_spec.py` | Lance une session sur une spec, avec le modèle et le budget du palier |
| `.github/workflows/` | `ci` (tests, fmt/validate, plan sur PR), `deploy` (apply après merge), `destroy` (manuel), `credit-guard` toutes les heures, `run-spec` à la demande |
| `terraform/backend.hcl` | State distant sur Scaleway Object Storage (bucket passé à l'init) |

## Paliers

Le solde n'est exposé par aucune API : `restant = CREDIT_TOTAL_USD − dépenses de l'org depuis CREDIT_START − 5 $ de marge`.

| Palier | Restant | Sessions à la demande | Nocturnes |
|---|---|---|---|
| normal | ≥ 50 % | Opus 5.5, 5 $ max | actives |
| econome | ≥ 20 % | Sonnet 5.5, 3 $ max | actives |
| survie | ≥ 5 % | Sonnet 5.5, 1,50 $ max | en pause |
| arret | < 5 % ou expiré | aucune | en pause |

Si `CREDIT_EXPIRES` est défini, le budget par session est en plus plafonné à ¼ du rythme `restant / jours restants`, pour étaler les crédits jusqu'à l'expiration. Les seuils sont dans `TIERS`, en haut de `credit_guard.py`.

Les déploiements nocturnes ont leur propre plafond fixe (`session_budget_cents`, déclaré dans Terraform) : le garde ne fait que les mettre en pause, donc `terraform plan` ne voit aucune dérive.

## Mise en route

### 1. Côté Anthropic (Console)
1. Crée un workspace `agent-lab` et une **clé API** dedans.
2. Crée une **clé Admin API** (Settings > Admin keys) pour lire les coûts.
3. Note l'ID de l'organisation (`ant auth status` ou Console).

### 2. Côté GitHub
1. Crée un dépôt de test, par ex. `agent-lab-playground` (un mini-projet Python ou Node), et **protège sa branche `main`**.
2. Copie `examples/specs/001-hello-cli.md` dans `specs/` de ce dépôt.
3. Crée un **token fine-grained** limité à ce dépôt : Contents et Pull requests en écriture, Issues en lecture.

### 3. Côté Scaleway (state Terraform)
Le state vit dans un bucket Object Storage, partagé par la CI et ton poste (pas besoin de VPS).
1. Crée un bucket **privé** en `fr-par`, avec le **versioning** activé (pour récupérer un state abîmé).
2. Crée une application IAM avec une politique `ObjectStorageFullAccess` limitée au projet, et une clé d'API pour elle.

### 4. Terraform
Le chemin normal passe par la CI (voir « CI/CD » plus bas). En local, pour un `plan` :
```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars   # organization_id, éventuellement nightly_projects
export AWS_ACCESS_KEY_ID=SCW...                # clé d'API Scaleway
export AWS_SECRET_ACCESS_KEY=...
export ANTHROPIC_API_KEY=sk-ant-...            # clé du workspace agent-lab
export TF_VAR_github_token=github_pat_...
terraform init -backend-config=backend.hcl -backend-config="bucket=<ton-bucket>"
terraform plan
terraform output -json lab > ../lab.json
```
Garde `terraform.tfvars` aligné sur les variables GitHub (`ANTHROPIC_ORG_ID`, `NIGHTLY_PROJECTS`) : c'est la CI qui applique.

### 5. Premier test, en local
```bash
export ANTHROPIC_ADMIN_KEY=sk-ant-admin...
export CREDIT_TOTAL_USD=500 CREDIT_START=2026-12-01T00:00:00Z   # tes vraies valeurs
export LAB_GITHUB_TOKEN=$TF_VAR_github_token

python scripts/credit_guard.py --dry-run          # palier actuel
python scripts/run_spec.py --dry-run --repo https://github.com/<toi>/agent-lab-playground --spec specs/001-hello-cli.md
python scripts/run_spec.py           --repo https://github.com/<toi>/agent-lab-playground --spec specs/001-hello-cli.md
```
Suis la session dans la Console (Managed Agents > Sessions) : tu y vois les itérations de l'outcome et le verdict du grader. Une PR doit apparaître sur le dépôt de test.

## CI/CD

`main` est protégée : pas de push direct ni de force-push, tout passe par une PR dont les checks `tests` et `terraform` sont verts, historique linéaire.

| Workflow | Déclencheur | Ce qu'il fait |
|---|---|---|
| `ci` | PR, push sur `main` | Tests hors ligne, `fmt -check`, `validate` ; sur les PR du dépôt, `terraform plan` contre le state réel (dans le résumé du job) |
| `deploy` | merge sur `main` touchant `terraform/`, `prompts/`, `rubrics/` ; ou manuel | `plan`, puis si changements, `apply` après **approbation de l'environnement `production`** |
| `destroy` | manuel, input `destroy` | Approbation `production`, lève `deletion_protection` (apply ciblé), puis `terraform destroy` |
| `credit-guard` | toutes les heures | Palier de crédits, pause/relance des nocturnes |
| `run-spec` | manuel | Lit les IDs dans le state, lance une session sur une spec |

Tous les jobs qui touchent au state partagent un groupe de concurrence et le verrou S3 (`use_lockfile`). Tant que `TF_STATE_BUCKET` (resp. `CREDIT_TOTAL_USD`) n'est pas défini, `deploy` et le `plan` (resp. `credit-guard`) sont simplement sautés.

À configurer dans Settings du dépôt :
- **Secrets** : `ANTHROPIC_API_KEY`, `ANTHROPIC_ADMIN_KEY`, `LAB_GITHUB_TOKEN`, `SCW_ACCESS_KEY`, `SCW_SECRET_KEY`
- **Variables** : `TF_STATE_BUCKET`, `ANTHROPIC_ORG_ID`, `CREDIT_TOTAL_USD`, `CREDIT_START`, et en option `CREDIT_EXPIRES`, `NIGHTLY_PROJECTS` (JSON, ex. `{"sandbox":{"repo_url":"https://github.com/<toi>/agent-lab-playground"}}`), `LAB_GITHUB_TOKEN_VERSION` (à incrémenter après rotation du token)

Pour le passage de nuit, renseigne `NIGHTLY_PROJECTS` puis relance `deploy` : chaque nuit, l'agent prend la prochaine spec `status: todo`.

## Écrire une spec
Un fichier `specs/NNN-nom.md` dans le dépôt cible, avec `status: todo` en front matter et une section **Critères d'acceptation** numérotée : le grader s'en sert pour juger le travail. L'agent passe la spec à `in-review` (avec le lien de la PR) ou `blocked`.

## Limites connues
- Provider v0.1.0 et Managed Agents en bêta : le lock file (`.terraform.lock.hcl`) est à committer pour choisir quand monter de version.
- Pas de déclencheur natif sur événement GitHub : lancement par cron (déploiement) ou à la demande (`run-spec`).
- Les rapports de coût ont du retard : le plafond par session reste le vrai garde-fou, le palier est une régulation.
- Le state Terraform contient prompt et rubric en clair : ne le committe pas (déjà dans `.gitignore`).
- `terraform destroy` est bloqué par `deletion_protection` (variable, `true` par défaut) : passe par le workflow `destroy`, qui le lève avant de détruire.

## Tests
```bash
python scripts/test_offline.py
```
