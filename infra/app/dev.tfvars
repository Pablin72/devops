# Non-secret overrides for the dev environment (selected when branch is develop).
# Secrets and account-specific values are injected by GitHub Actions via TF_VAR_*.
environment                       = "dev"
project                           = "nttdevops"
location                          = "eastus2"
min_replicas                      = 1
max_replicas                      = 3
concurrent_requests_threshold     = 20
cpu                               = 0.25
memory                            = "0.5Gi"
log_level                         = "DEBUG"
publisher_name                    = "NTT DevOps Service (Dev)"
apim_purge_soft_delete_on_destroy = true
