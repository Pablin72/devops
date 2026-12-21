resource "random_string" "suffix" {
  length  = 6
  special = false
  upper   = false
}

resource "azurerm_resource_group" "shared" {
  name     = "rg-${var.project}-shared"
  location = var.location
  tags     = var.tags
}

# Single Basic ACR shared by dev and prod to minimize cost and enforce build-once/promote-many.
resource "azurerm_container_registry" "shared" {
  name                = substr("acr${var.project}${random_string.suffix.result}", 0, 50)
  resource_group_name = azurerm_resource_group.shared.name
  location            = azurerm_resource_group.shared.location
  sku                 = "Basic"
  admin_enabled       = false
  tags                = var.tags
}
