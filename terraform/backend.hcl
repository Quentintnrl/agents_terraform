# Backend S3 sur Scaleway Object Storage (fr-par). Le bucket n'est pas ici :
# il est passé à l'init, par la variable GitHub TF_STATE_BUCKET en CI.
#   terraform -chdir=terraform init -backend-config=backend.hcl -backend-config="bucket=<ton-bucket>"
# Identifiants : clé d'API Scaleway dans AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY.
key    = "agent-lab/terraform.tfstate"
region = "fr-par"
endpoints = {
  s3 = "https://s3.fr-par.scw.cloud"
}

# Scaleway n'est pas AWS : pas de STS, d'IMDS ni de checksums CRC32 côté serveur.
skip_credentials_validation = true
skip_region_validation      = true
skip_requesting_account_id  = true
skip_metadata_api_check     = true
skip_s3_checksum            = true

# Verrou natif (fichier .tflock, écriture conditionnelle), sans DynamoDB.
use_lockfile = true
