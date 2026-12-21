module "devops_stack" {
  source = "../../modules/devops_stack"

  environment                   = "dev"
  project                       = var.project
  location                      = var.location
  acr_id                        = var.acr_id
  acr_login_server              = var.acr_login_server
  image_tag                     = var.image_tag
  min_replicas                  = 1
  max_replicas                  = 3
  concurrent_requests_threshold = 20
  cpu                           = 0.25
  memory                        = "0.5Gi"
  devops_api_key                = var.devops_api_key
  jwt_secret                    = var.jwt_secret
  jwt_issuer                    = "devops-service"
  jwt_audience                  = "devops-clients"
  log_level                     = "DEBUG"
  publisher_name                = "NTT DevOps Service (Dev)"
  publisher_email               = var.publisher_email
}
