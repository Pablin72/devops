output "resource_group_name" {
  description = "Environment resource group name."
  value       = azurerm_resource_group.this.name
}

output "apim_gateway_url" {
  description = "Public Azure API Management gateway URL (https://<HOST>)."
  value       = azurerm_api_management.this.gateway_url
}

output "devops_endpoint_url" {
  description = "Full public HTTPS URL for the /DevOps endpoint."
  value       = "${azurerm_api_management.this.gateway_url}/DevOps"
}

output "container_app_name" {
  description = "Name of the deployed Azure Container App."
  value       = azurerm_container_app.this.name
}

output "container_app_fqdn" {
  description = "FQDN of the backend Azure Container App ingress."
  value       = azurerm_container_app.this.ingress[0].fqdn
}

output "storage_table_endpoint" {
  description = "Azure Table Storage endpoint backing JWT anti-replay."
  value       = azurerm_storage_account.replay.primary_table_endpoint
}

output "app_insights_name" {
  description = "Application Insights instance name."
  value       = azurerm_application_insights.this.name
}
