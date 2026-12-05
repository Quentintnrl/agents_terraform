terraform {
  # Les arguments write-only (tokens GitHub) demandent Terraform 1.11 ou plus.
  required_version = ">= 1.11"

  required_providers {
    anthropic = {
      source  = "anthropics/anthropic"
      version = "~> 0.1"
    }
  }

  # State distant sur Scaleway Object Storage, partagé par la CI et le poste local.
  # Configuration partielle : voir backend.hcl (le bucket est passé à l'init).
  backend "s3" {}
}

provider "anthropic" {
  organization_id = var.organization_id
  # Clé API du workspace « agent-lab » via ANTHROPIC_API_KEY.
}
