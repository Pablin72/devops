output "apim_gateway_url" {
  description = "Dev APIM gateway URL."
  value       = module.devops_stack.apim_gateway_url
}

output "devops_endpoint_url" {
  description = "Dev /DevOps endpoint URL."
  value       = module.devops_stack.devops_endpoint_url
}

output "container_app_name" {
  description = "Dev Container App name."
  value       = module.devops_stack.container_app_name
}

output "container_app_fqdn" {
  description = "Dev Container App FQDN."
  value       = module.devops_stack.container_app_fqdn
}
