"""Petit client HTTP (bibliothèque standard uniquement) pour l'API Claude."""

import json
import os
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.anthropic.com"
VERSION = "2023-06-01"
MANAGED_AGENTS_BETA = "managed-agents-2026-04-01"


class ApiError(RuntimeError):
    pass


def _request(method, path, key, params=None, body=None, beta=None):
    url = f"{API}{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params, doseq=True)
    headers = {
        "x-api-key": key,
        "anthropic-version": VERSION,
        "content-type": "application/json",
        "user-agent": "agent-lab/0.1",
    }
    if beta:
        headers["anthropic-beta"] = beta
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        raise ApiError(f"{method} {path} -> {e.code}: {e.read().decode(errors='replace')}") from None


def _env(name):
    value = os.environ.get(name)
    if not value:
        raise SystemExit(f"Variable d'environnement manquante : {name}")
    return value


# --- Coûts (clé Admin API) ---------------------------------------------------

def spent_cents_since(starting_at):
    """Somme des coûts de l'organisation depuis `starting_at` (RFC 3339), en cents USD."""
    key = _env("ANTHROPIC_ADMIN_KEY")
    total, page = 0.0, None
    while True:
        params = {"starting_at": starting_at, "bucket_width": "1d", "limit": 31}
        if page:
            params["page"] = page
        res = _request("GET", "/v1/organizations/cost_report", key, params=params)
        for bucket in res.get("data", []):
            for item in bucket.get("results", []):
                if item.get("currency", "USD") != "USD":
                    raise ApiError(f"Devise inattendue : {item.get('currency')}")
                total += float(item["amount"])  # en cents, décimal
        if not res.get("has_more"):
            return total
        page = res["next_page"]


# --- Managed Agents (clé API du workspace) ----------------------------------

def _ma(method, path, **kw):
    params = dict(kw.pop("params", {}) or {})
    params["beta"] = "true"
    return _request(method, path, _env("ANTHROPIC_API_KEY"), params=params,
                    beta=MANAGED_AGENTS_BETA, **kw)


def list_lab_deployments():
    """Déploiements actifs ou en pause portant metadata.managed-by = agent-lab."""
    out, page = [], None
    while True:
        params = {"limit": 100}
        if page:
            params["page"] = page
        res = _ma("GET", "/v1/deployments", params=params)
        out += [d for d in res.get("data", [])
                if (d.get("metadata") or {}).get("managed-by") == "agent-lab"
                and not d.get("archived_at")]
        page = res.get("next_page")
        if not page:
            return out


def pause_deployment(deployment_id):
    return _ma("POST", f"/v1/deployments/{deployment_id}/pause")


def unpause_deployment(deployment_id):
    return _ma("POST", f"/v1/deployments/{deployment_id}/unpause")


def create_session(body):
    return _ma("POST", "/v1/sessions", body=body)
