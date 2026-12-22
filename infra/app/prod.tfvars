# Non-secret overrides for the prod environment (selected when branch is master or tag v*.*.*).
# Secrets and account-specific values are injected by GitHub Actions via TF_VAR_*.
environment = "prod"
project     = "nttdevops"
# Must match the region of the shared Container App Environment (eastus2).
location                          = "eastus2"
min_replicas                      = 2
max_replicas                      = 5
concurrent_requests_threshold     = 20
cpu                               = 0.25
memory                            = "0.5Gi"
log_level                         = "INFO"
publisher_name                    = "NTT DevOps Service"
apim_purge_soft_delete_on_destroy = false
