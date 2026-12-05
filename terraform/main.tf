locals {
  github_mcp_url = "https://api.githubcopilot.com/mcp/"
  rubric         = file("${path.module}/../rubrics/default.md")

  # Étiquette posée sur tout ce que ce repo crée : le garde-crédits ne met
  # en pause que les déploiements qui la portent.
  lab_metadata = {
    managed-by = "agent-lab"
  }
}

# --- Sandbox -----------------------------------------------------------------

resource "anthropic_beta_environment" "sandbox" {
  name        = "agent-lab-sandbox"
  description = "Sandbox des agents spec-driven : registres de paquets, GitHub et serveurs MCP de l'agent."

  config = {
    cloud = {
      networking = {
        limited = {
          allowed_hosts          = ["github.com", "api.github.com", "codeload.github.com"]
          allow_mcp_servers      = true
          allow_package_managers = true
        }
      }
    }
  }

  deletion_protection = var.deletion_protection
  metadata            = local.lab_metadata
}

# --- Identifiants --------------------------------------------------------------

resource "anthropic_beta_vault" "lab" {
  display_name        = "agent-lab"
  deletion_protection = var.deletion_protection
  metadata            = local.lab_metadata
}

# Utilisé par le serveur GitHub MCP (ouverture de PR). Après une rotation,
# incrémente var.github_token_version.
resource "anthropic_beta_vault_credential" "github_mcp" {
  vault_id     = anthropic_beta_vault.lab.id
  display_name = "github-mcp"

  auth = {
    static_bearer = {
      mcp_server_url   = local.github_mcp_url
      token_wo         = var.github_token
      token_wo_version = var.github_token_version
    }
  }
}

# --- Agent ---------------------------------------------------------------------

resource "anthropic_beta_agent" "spec_coder" {
  name        = "spec-coder"
  description = "Implémente une spec markdown jusqu'à une PR prête à relire."
  system      = file("${path.module}/../prompts/spec-coder.md")

  model = {
    id = var.default_model
  }

  mcp_servers = [
    { url = { name = "github", url = local.github_mcp_url } },
  ]

  tools = [
    {
      # Personne ne valide en direct : tout est auto-approuvé.
      # Le garde-fou réel, c'est le périmètre du token GitHub + la protection
      # de la branche par défaut côté GitHub.
      agent_toolset_20260401 = {
        default_config = {
          permission_policy = "always_allow"
        }
      }
    },
    {
      mcp_toolset = {
        mcp_server_name = "github"
        default_config = {
          permission_policy = "always_allow"
        }
      }
    },
  ]

  deletion_protection = var.deletion_protection
  metadata            = local.lab_metadata
}

# --- Déploiements nocturnes (optionnels) --------------------------------------

resource "anthropic_beta_deployment" "nightly" {
  for_each = var.nightly_projects

  name           = "agent-lab-nightly-${each.key}"
  description    = "Chaque nuit : implémente la prochaine spec `status: todo` de ${each.value.repo_url}."
  environment_id = anthropic_beta_environment.sandbox.id
  vault_ids      = [anthropic_beta_vault.lab.id]

  # Suit la dernière version de l'agent à chaque apply.
  agent = {
    agent = {
      id      = anthropic_beta_agent.spec_coder.id
      version = anthropic_beta_agent.spec_coder.version
    }
  }

  resources = [
    {
      github_repository = {
        url                            = each.value.repo_url
        checkout                       = { branch = { name = each.value.branch } }
        authorization_token_wo         = var.github_token
        authorization_token_wo_version = var.github_token_version
      }
    },
  ]

  # Plafond dur copié sur chaque session lancée par ce déploiement.
  budget = {
    limit = {
      max_list_cost = {
        amount   = var.session_budget_cents
        currency = "USD"
      }
    }
  }

  schedule = {
    cron = {
      expression = each.value.cron
      timezone   = "Europe/Paris"
    }
  }

  # Spec-driven natif : la spec est la description de l'outcome, le rubric
  # est évalué par un grader à contexte séparé, qui renvoie l'agent corriger.
  initial_events = [
    {
      user_define_outcome = {
        description    = <<-EOT
          Dans le dépôt monté sous /workspace, ouvre le dossier specs/. Prends la
          spec `status: todo` dont le nom de fichier est le premier par ordre
          alphabétique, et implémente-la en suivant tes instructions. S'il n'y a
          aucune spec `status: todo`, ne modifie rien et termine.
        EOT
        max_iterations = 3
        rubric = {
          text = { content = local.rubric }
        }
      }
    },
  ]

  metadata = local.lab_metadata
}
