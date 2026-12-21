output "apim_gateway_url" {
  description = "Prod APIM gateway URL (use as HOST)."
  value       = module.devops_stack.apim_gateway_url
}

output "devops_endpoint_url" {
  description = "Prod /DevOps endpoint URL."
  value       = module.devops_stack.devops_endpoint_url
}

output "container_app_name" {
  description = "Prod Container App name."
  value       = module.devops_stack.container_app_name
}

output "container_app_fqdn" {
  description = "Prod Container App FQDN."
  value       = module.devops_stack.container_app_fqdn
}
