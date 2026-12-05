terraform {
  # Les arguments write-only (tokens GitHub) demandent Terraform 1.11 ou plus.
  required_version = ">= 1.11"

  required_providers {
    anthropic = {
      source  = "anthropics/anthropic"
      version = "~> 0.1"
    }
  }

  # Le state contient les prompts et les rubrics en clair : ne le committe jamais.
  # Pour un test perso, le backend local suffit (terraform.tfstate est dans .gitignore).
  # Plus tard : backend distant chiffré (HCP Terraform gratuit, ou S3 + KMS).
}

provider "anthropic" {
  organization_id = var.organization_id
  # Clé API du workspace « agent-lab » via ANTHROPIC_API_KEY.
}
