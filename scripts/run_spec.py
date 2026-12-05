#!/usr/bin/env python3
"""Lance une session spec-coder sur UNE spec, avec modèle et budget adaptés aux crédits.

La spec vit dans le dépôt cible (ex. specs/001-login.md) ; l'agent la lit dans
la sandbox. Le rubric générique (rubrics/default.md) sert de critère de « fait » :
un grader à contexte séparé l'évalue et renvoie l'agent corriger (3 essais max).

Variables : celles de credit_guard.py, plus
  LAB_GITHUB_TOKEN  token GitHub fine-grained (le même que pour Terraform)

Exemples :
  terraform -chdir=terraform output -json lab > lab.json
  python scripts/run_spec.py --repo https://github.com/Quentintnrl/agent-lab-playground \\
      --spec specs/001-hello.md
  python scripts/run_spec.py ... --dry-run   # affiche la requête sans rien lancer
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import credit_guard  # noqa: E402
import lab_api  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def build_request(lab, state, repo, spec, branch, github_token, max_iterations, model=None, budget=None):
    with open(os.path.join(ROOT, "rubrics", "default.md")) as f:
        rubric = f.read()
    model = model or state["model"]
    budget = budget or state["session_budget_cents"]
    return {
        "title": f"spec-coder · {spec}",
        "agent": {
            "type": "agent_with_overrides",
            "id": lab["agent_id"],
            "model": model,  # remplace le modèle de l'agent pour cette session seulement
        },
        "environment_id": lab["environment_id"],
        "vault_ids": [lab["vault_id"]],
        "resources": [{
            "type": "github_repository",
            "url": repo,
            "checkout": {"type": "branch", "name": branch},
            "authorization_token": github_token,
        }],
        "budget": {
            "type": "limit",
            "max_list_cost": {"amount": str(int(budget)), "currency": "USD"},
        },
        "metadata": {"managed-by": "agent-lab", "spec": spec[:500], "tier": state["tier"]},
        "initial_events": [{
            "type": "user.define_outcome",
            "description": f"Implémente la spec `{spec}` du dépôt monté sous /workspace, "
                           "en suivant tes instructions.",
            "rubric": {"type": "text", "content": rubric},
            "max_iterations": max_iterations,
        }],
    }


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--repo", required=True, help="https://github.com/<owner>/<repo>, sans .git")
    p.add_argument("--spec", required=True, help="chemin de la spec dans le dépôt, ex. specs/001-x.md")
    p.add_argument("--branch", default="main")
    p.add_argument("--lab", default="lab.json", help="sortie de `terraform output -json lab`")
    p.add_argument("--max-iterations", type=int, default=3)
    p.add_argument("--model", help="force un modèle (ignore le palier)")
    p.add_argument("--budget-cents", type=int, help="force un budget (ignore le palier)")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    with open(args.lab) as f:
        lab = json.load(f)

    state = credit_guard.current_state()
    print(f"Palier {state['tier']} · restant {state['remaining_usd']} $", file=sys.stderr)
    if state["tier"] == "arret":
        print("Crédits trop bas : aucune session lancée.", file=sys.stderr)
        return 0

    token = os.environ.get("LAB_GITHUB_TOKEN") or ("<token>" if args.dry_run else None)
    if not token:
        sys.exit("LAB_GITHUB_TOKEN manquant")

    body = build_request(lab, state, args.repo, args.spec, args.branch, token,
                         args.max_iterations, args.model, args.budget_cents)
    if args.dry_run:
        body["resources"][0]["authorization_token"] = "***"
        print(json.dumps(body, indent=2, ensure_ascii=False))
        return 0

    session = lab_api.create_session(body)
    print(json.dumps({"session_id": session.get("id"), "status": session.get("status"),
                      "model": body["agent"]["model"],
                      "budget_usd": int(body["budget"]["max_list_cost"]["amount"]) / 100},
                     indent=2))
    print("Suivi : Claude Console > Managed Agents > Sessions", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
