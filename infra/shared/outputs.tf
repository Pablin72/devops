output "resource_group_name" {
  description = "Shared resource group name."
  value       = azurerm_resource_group.shared.name
}

output "acr_id" {
  description = "Resource ID of the shared Azure Container Registry."
  value       = azurerm_container_registry.shared.id
}

output "acr_name" {
  description = "Name of the shared Azure Container Registry."
  value       = azurerm_container_registry.shared.name
}

output "acr_login_server" {
  description = "Login server URL of the shared Azure Container Registry."
  value       = azurerm_container_registry.shared.login_server
}
