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
| `.github/workflows/` | `credit-guard` toutes les heures, `run-spec` à la demande |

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

### 3. Terraform
```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars   # organization_id, éventuellement nightly_projects
export ANTHROPIC_API_KEY=sk-ant-...            # clé du workspace agent-lab
export TF_VAR_github_token=github_pat_...
terraform init
terraform plan
terraform apply
terraform output -json lab > ../lab.json
```

### 4. Premier test, en local
```bash
export ANTHROPIC_ADMIN_KEY=sk-ant-admin...
export CREDIT_TOTAL_USD=500 CREDIT_START=2026-12-01T00:00:00Z   # tes vraies valeurs
export LAB_GITHUB_TOKEN=$TF_VAR_github_token

python scripts/credit_guard.py --dry-run          # palier actuel
python scripts/run_spec.py --dry-run --repo https://github.com/<toi>/agent-lab-playground --spec specs/001-hello-cli.md
python scripts/run_spec.py           --repo https://github.com/<toi>/agent-lab-playground --spec specs/001-hello-cli.md
```
Suis la session dans la Console (Managed Agents > Sessions) : tu y vois les itérations de l'outcome et le verdict du grader. Une PR doit apparaître sur le dépôt de test.

### 5. Automatiser (facultatif)
Dans les paramètres du dépôt `agent-lab` sur GitHub :
- **Secrets** : `ANTHROPIC_API_KEY`, `ANTHROPIC_ADMIN_KEY`, `LAB_GITHUB_TOKEN`
- **Variables** : `CREDIT_TOTAL_USD`, `CREDIT_START`, `CREDIT_EXPIRES` (facultatif), `LAB_IDS` (contenu de `lab.json`)

Pour le passage de nuit, ajoute le projet dans `nightly_projects` puis `terraform apply` : chaque nuit, l'agent prend la prochaine spec `status: todo`.

## Écrire une spec
Un fichier `specs/NNN-nom.md` dans le dépôt cible, avec `status: todo` en front matter et une section **Critères d'acceptation** numérotée : le grader s'en sert pour juger le travail. L'agent passe la spec à `in-review` (avec le lien de la PR) ou `blocked`.

## Limites connues
- Provider v0.1.0 et Managed Agents en bêta : le lock file (`.terraform.lock.hcl`) est à committer pour choisir quand monter de version.
- Pas de déclencheur natif sur événement GitHub : lancement par cron (déploiement) ou à la demande (`run-spec`).
- Les rapports de coût ont du retard : le plafond par session reste le vrai garde-fou, le palier est une régulation.
- Le state Terraform contient prompt et rubric en clair : ne le committe pas (déjà dans `.gitignore`).
- `terraform destroy` est bloqué par `deletion_protection` (actif par défaut) : passe-le à `false` et applique d'abord.

## Tests
```bash
python scripts/test_offline.py
```
