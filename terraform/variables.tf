variable "organization_id" {
  description = "ID de ton organisation Claude Console (`ant auth status`)."
  type        = string
}

variable "github_token" {
  description = "Token GitHub fine-grained, limité aux repos de test : Contents + Pull requests en écriture, Issues en lecture."
  type        = string
  sensitive   = true
  ephemeral   = true
}

variable "github_token_version" {
  description = "À incrémenter à chaque rotation du token (Terraform ne voit pas les valeurs write-only)."
  type        = number
  default     = 1
}

variable "default_model" {
  description = "Modèle par défaut de l'agent. Le lanceur de spec peut le remplacer par session selon le palier de crédits."
  type        = string
  default     = "claude-sonnet-5-5"
}

variable "session_budget_cents" {
  description = "Plafond dur par session lancée par un déploiement, en cents USD (\"300\" = 3 $)."
  type        = string
  default     = "300"
}

variable "nightly_projects" {
  description = <<-EOT
    Projets traités chaque nuit : l'agent prend la prochaine spec `status: todo` dans `specs/`.
    Laisse vide pour ne créer aucun déploiement planifié.
  EOT
  type = map(object({
    repo_url = string # https://github.com/<owner>/<repo>, sans .git
    branch   = optional(string, "main")
    cron     = optional(string, "17 2 * * *") # 02:17, heure de Paris
  }))
  default = {}
}

variable "deletion_protection" {
  description = "Empêche Terraform de supprimer l'agent, l'environnement et le vault. Le workflow destroy le passe à false avant de détruire."
  type        = bool
  default     = true
}
