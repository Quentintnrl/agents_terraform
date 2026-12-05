#!/usr/bin/env python3
"""Garde-crédits : calcule le crédit restant et en déduit un palier.

- Le palier fixe le modèle et le budget des sessions lancées par run_spec.py.
- En palier « survie » ou « arrêt », il met en pause les déploiements nocturnes
  (metadata managed-by = agent-lab) ; il les relance quand le crédit le permet.

Aucun endpoint ne donne le solde : restant = CREDIT_TOTAL_USD − dépenses de
l'organisation depuis CREDIT_START. Toute la consommation de l'organisation
compte, puisque les crédits sont communs.

Variables :
  CREDIT_TOTAL_USD    crédit offert au départ, en dollars (ex. 500)
  CREDIT_START        date d'attribution, RFC 3339 (ex. 2026-12-01T00:00:00Z)
  CREDIT_EXPIRES      facultatif : date d'expiration, RFC 3339
  ANTHROPIC_ADMIN_KEY clé Admin API (lecture des coûts)
  ANTHROPIC_API_KEY   clé du workspace agent-lab (pause/relance)

Usage :
  python scripts/credit_guard.py            # calcule et applique
  python scripts/credit_guard.py --dry-run  # calcule seulement
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(__file__))
import lab_api  # noqa: E402

# Seuils sur la part de crédit restante. Modèle et budget s'appliquent aux
# sessions lancées à la demande ; `nightly` dit si les déploiements tournent.
TIERS = [
    # (nom,      part min, modèle,              budget/session (cents), nightly)
    ("normal",   0.50,     "claude-opus-5-5",   500,                     True),
    ("econome",  0.20,     "claude-sonnet-5-5", 300,                     True),
    ("survie",   0.05,     "claude-sonnet-5-5", 150,                     False),
    ("arret",    0.0,      None,                0,                       False),
]

# Marge pour le retard des rapports de coût et les sessions en cours.
SAFETY_MARGIN_CENTS = 500


def _parse(ts):
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def compute_state(total_usd, start, expires=None, spent_cents=None, now=None):
    """Logique pure (testable sans réseau)."""
    now = now or datetime.now(timezone.utc)
    total_cents = round(float(total_usd) * 100)
    if spent_cents is None:
        spent_cents = lab_api.spent_cents_since(start)
    remaining = max(0.0, total_cents - spent_cents - SAFETY_MARGIN_CENTS)
    ratio = remaining / total_cents if total_cents else 0.0

    name, _, model, budget, nightly = next(t for t in TIERS if ratio >= t[1])

    # Crédits qui expirent : on ne dépasse pas ce qu'il faut dépenser par jour
    # pour finir pile à l'expiration, donc le budget de session est plafonné
    # à un quart de l'allocation quotidienne.
    daily_allowance = None
    if expires:
        days_left = max((_parse(expires) - now).total_seconds() / 86400, 1 / 24)
        daily_allowance = remaining / days_left
        if budget:
            budget = int(max(50, min(budget, daily_allowance / 4)))
        if now >= _parse(expires):
            name, model, budget, nightly = "arret", None, 0, False

    return {
        "tier": name,
        "model": model,
        "session_budget_cents": budget,
        "nightly_enabled": nightly,
        "remaining_usd": round(remaining / 100, 2),
        "spent_usd": round(spent_cents / 100, 2),
        "remaining_ratio": round(ratio, 3),
        "daily_allowance_usd": round(daily_allowance / 100, 2) if daily_allowance is not None else None,
        "computed_at": now.isoformat(timespec="seconds"),
    }


def current_state():
    return compute_state(
        os.environ.get("CREDIT_TOTAL_USD") or sys.exit("CREDIT_TOTAL_USD manquant"),
        os.environ.get("CREDIT_START") or sys.exit("CREDIT_START manquant"),
        os.environ.get("CREDIT_EXPIRES") or None,
    )


def apply(state):
    """Met en pause ou relance les déploiements nocturnes selon le palier."""
    actions = []
    for d in lab_api.list_lab_deployments():
        paused = d.get("status") == "paused"
        reason = d.get("paused_reason") or {}
        if not state["nightly_enabled"] and not paused:
            lab_api.pause_deployment(d["id"])
            actions.append(f"pause {d['name']}")
        # On ne relance que ce qui a été mis en pause manuellement (par nous) :
        # une pause sur erreur (agent archivé, vault absent…) reste visible.
        elif state["nightly_enabled"] and paused and "manual" in reason:
            lab_api.unpause_deployment(d["id"])
            actions.append(f"relance {d['name']}")
    return actions


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--dry-run", action="store_true", help="calcule sans toucher aux déploiements")
    args = p.parse_args()

    state = current_state()
    state["actions"] = [] if args.dry_run else apply(state)
    print(json.dumps(state, indent=2, ensure_ascii=False))

    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as f:
            f.write(f"### Crédits : palier `{state['tier']}`\n\n")
            f.write(f"- Restant : **{state['remaining_usd']} $** ({state['remaining_ratio']:.0%})\n")
            f.write(f"- Dépensé depuis le début : {state['spent_usd']} $\n")
            if state["daily_allowance_usd"] is not None:
                f.write(f"- Rythme conseillé : {state['daily_allowance_usd']} $/jour\n")
            f.write(f"- Actions : {', '.join(state['actions']) or 'aucune'}\n")


if __name__ == "__main__":
    main()
