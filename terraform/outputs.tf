# Lus par scripts/run_spec.py :
#   terraform -chdir=terraform output -json lab > lab.json
output "lab" {
  description = "IDs nécessaires pour lancer une session à la demande."
  value = {
    agent_id       = anthropic_beta_agent.spec_coder.id
    agent_version  = anthropic_beta_agent.spec_coder.version
    environment_id = anthropic_beta_environment.sandbox.id
    vault_id       = anthropic_beta_vault.lab.id
  }
}

output "nightly" {
  description = "État et prochaines exécutions des déploiements nocturnes."
  value = {
    for k, d in anthropic_beta_deployment.nightly : k => {
      id       = d.id
      status   = d.status
      upcoming = d.schedule.cron.upcoming_runs_at
    }
  }
}
