locals {
  base_tags = merge(
    {
      project     = "ntt-devops"
      environment = var.environment
      managed_by  = "terraform"
    },
    var.tags
  )
  jwt_table_name = "usedjtis"
}

resource "random_string" "suffix" {
  length  = 6
  special = false
  upper   = false
}

resource "random_password" "origin_verify" {
  length  = 40
  special = false
}

resource "azurerm_resource_group" "this" {
  name     = "rg-${var.project}-${var.environment}"
  location = var.location
  tags     = local.base_tags
}

# Cost-capped Log Analytics workspace (stays well within the 5 GB/month free grant).
resource "azurerm_log_analytics_workspace" "this" {
  name                = "law-${var.project}-${var.environment}"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  sku                 = "PerGB2018"
  retention_in_days   = 30
  daily_quota_gb      = 0.2
  tags                = local.base_tags
}

resource "azurerm_application_insights" "this" {
  name                = "appi-${var.project}-${var.environment}"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  workspace_id        = azurerm_log_analytics_workspace.this.id
  application_type    = "web"
  tags                = local.base_tags
}

# Passwordless User-Assigned Managed Identity for ACR pull + Azure Table Storage access.
resource "azurerm_user_assigned_identity" "app" {
  name                = "id-${var.project}-${var.environment}"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  tags                = local.base_tags
}

resource "azurerm_role_assignment" "acr_pull" {
  scope                = var.acr_id
  role_definition_name = "AcrPull"
  principal_id         = azurerm_user_assigned_identity.app.principal_id
}

# Distributed anti-replay store for single-use JWT IDs (jti) across >= 2 replicas.
resource "azurerm_storage_account" "replay" {
  name                            = substr("st${var.project}${var.environment}${random_string.suffix.result}", 0, 24)
  resource_group_name             = azurerm_resource_group.this.name
  location                        = azurerm_resource_group.this.location
  account_tier                    = "Standard"
  account_replication_type        = "LRS"
  min_tls_version                 = "TLS1_2"
  allow_nested_items_to_be_public = false
  tags                            = local.base_tags
}

resource "azurerm_storage_table" "used_jtis" {
  name                 = local.jwt_table_name
  storage_account_name = azurerm_storage_account.replay.name
}

resource "azurerm_role_assignment" "table_contributor" {
  scope                = azurerm_storage_account.replay.id
  role_definition_name = "Storage Table Data Contributor"
  principal_id         = azurerm_user_assigned_identity.app.principal_id
}

resource "azurerm_container_app_environment" "this" {
  name                       = "cae-${var.project}-${var.environment}"
  location                   = azurerm_resource_group.this.location
  resource_group_name        = azurerm_resource_group.this.name
  log_analytics_workspace_id = azurerm_log_analytics_workspace.this.id
  tags                       = local.base_tags
}

resource "azurerm_container_app" "this" {
  name                         = "ca-${var.project}-${var.environment}"
  container_app_environment_id = azurerm_container_app_environment.this.id
  resource_group_name          = azurerm_resource_group.this.name
  revision_mode                = "Single"
  tags                         = local.base_tags

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.app.id]
  }

  registry {
    server   = var.acr_login_server
    identity = azurerm_user_assigned_identity.app.id
  }

  secret {
    name  = "devops-api-key"
    value = var.devops_api_key
  }

  secret {
    name  = "jwt-secret"
    value = var.jwt_secret
  }

  secret {
    name  = "origin-verify-secret"
    value = random_password.origin_verify.result
  }

  template {
    min_replicas = var.min_replicas
    max_replicas = var.max_replicas

    http_scale_rule {
      name                = "http-concurrent-requests"
      concurrent_requests = tostring(var.concurrent_requests_threshold)
    }

    container {
      name   = "devops-service"
      image  = "${var.acr_login_server}/${var.image_name}:${var.image_tag}"
      cpu    = var.cpu
      memory = var.memory

      env {
        name        = "DEVOPS_API_KEY"
        secret_name = "devops-api-key"
      }

      env {
        name        = "JWT_SECRET"
        secret_name = "jwt-secret"
      }

      env {
        name  = "JWT_ALGORITHM"
        value = "HS256"
      }

      env {
        name  = "JWT_ISSUER"
        value = var.jwt_issuer
      }

      env {
        name  = "JWT_AUDIENCE"
        value = var.jwt_audience
      }

      env {
        name  = "JWT_TTL_SECONDS"
        value = tostring(var.jwt_ttl_seconds)
      }

      env {
        name  = "ROTATE_JWT_HEADER"
        value = tostring(var.rotate_jwt_header)
      }

      env {
        name  = "TOKEN_STORE_BACKEND"
        value = "azure_table"
      }

      env {
        name  = "AZURE_TABLE_NAME"
        value = azurerm_storage_table.used_jtis.name
      }

      env {
        name  = "AZURE_TABLE_ACCOUNT_URL"
        value = azurerm_storage_account.replay.primary_table_endpoint
      }

      # Required so DefaultAzureCredential selects the User-Assigned Managed Identity.
      env {
        name  = "AZURE_CLIENT_ID"
        value = azurerm_user_assigned_identity.app.client_id
      }

      env {
        name  = "ORIGIN_VERIFY_HEADER"
        value = "X-Origin-Verify"
      }

      env {
        name        = "ORIGIN_VERIFY_SECRET"
        secret_name = "origin-verify-secret"
      }

      env {
        name  = "LOG_LEVEL"
        value = var.log_level
      }

      # TCP probes preserve /DevOps as literally the single HTTP endpoint.
      startup_probe {
        transport               = "TCP"
        port                    = 8080
        initial_delay           = 2
        interval_seconds        = 5
        failure_count_threshold = 6
      }

      readiness_probe {
        transport        = "TCP"
        port             = 8080
        interval_seconds = 10
      }

      liveness_probe {
        transport        = "TCP"
        port             = 8080
        interval_seconds = 30
      }
    }
  }

  ingress {
    external_enabled           = true
    target_port                = 8080
    transport                  = "auto"
    allow_insecure_connections = false

    traffic_weight {
      percentage      = 100
      latest_revision = true
    }
  }

  depends_on = [
    azurerm_role_assignment.acr_pull,
    azurerm_role_assignment.table_contributor,
  ]
}

# Serverless API Manager (Consumption_0: 1M free calls/month, fast provisioning).
resource "azurerm_api_management" "this" {
  name                = "apim-${var.project}-${var.environment}-${random_string.suffix.result}"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  publisher_name      = var.publisher_name
  publisher_email     = var.publisher_email
  sku_name            = "Consumption_0"
  tags                = local.base_tags
}

resource "azurerm_api_management_logger" "appinsights" {
  name                = "logger-appinsights"
  api_management_name = azurerm_api_management.this.name
  resource_group_name = azurerm_resource_group.this.name
  resource_id         = azurerm_application_insights.this.id

  application_insights {
    instrumentation_key = azurerm_application_insights.this.instrumentation_key
  }
}

resource "azurerm_api_management_named_value" "api_key" {
  name                = "devops-api-key"
  resource_group_name = azurerm_resource_group.this.name
  api_management_name = azurerm_api_management.this.name
  display_name        = "devops-api-key"
  value               = var.devops_api_key
  secret              = true
}

resource "azurerm_api_management_named_value" "jwt_secret_b64" {
  name                = "devops-jwt-secret-b64"
  resource_group_name = azurerm_resource_group.this.name
  api_management_name = azurerm_api_management.this.name
  display_name        = "devops-jwt-secret-b64"
  value               = base64encode(var.jwt_secret)
  secret              = true
}

resource "azurerm_api_management_named_value" "origin_verify" {
  name                = "devops-origin-verify-secret"
  resource_group_name = azurerm_resource_group.this.name
  api_management_name = azurerm_api_management.this.name
  display_name        = "devops-origin-verify-secret"
  value               = random_password.origin_verify.result
  secret              = true
}

resource "azurerm_api_management_api" "devops" {
  name                  = "devops-api"
  resource_group_name   = azurerm_resource_group.this.name
  api_management_name   = azurerm_api_management.this.name
  revision              = "1"
  display_name          = "DevOps Microservice API"
  path                  = ""
  protocols             = ["https"]
  subscription_required = false
  service_url           = "https://${azurerm_container_app.this.ingress[0].fqdn}"
}

resource "azurerm_api_management_api_operation" "post_devops" {
  operation_id        = "post-devops"
  api_name            = azurerm_api_management_api.devops.name
  api_management_name = azurerm_api_management.this.name
  resource_group_name = azurerm_resource_group.this.name
  display_name        = "POST /DevOps"
  method              = "POST"
  url_template        = "/DevOps"
  description         = "Accepts POST requests with API key and unique JWT."
}

resource "azurerm_api_management_api_operation_policy" "post_devops" {
  api_name            = azurerm_api_management_api.devops.name
  api_management_name = azurerm_api_management.this.name
  resource_group_name = azurerm_resource_group.this.name
  operation_id        = azurerm_api_management_api_operation.post_devops.operation_id

  xml_content = templatefile("${path.module}/apim_post_policy.xml.tftpl", {
    jwt_issuer   = var.jwt_issuer
    jwt_audience = var.jwt_audience
  })

  depends_on = [
    azurerm_api_management_named_value.api_key,
    azurerm_api_management_named_value.jwt_secret_b64,
    azurerm_api_management_named_value.origin_verify,
  ]
}

resource "azurerm_api_management_api_operation" "disallowed_methods" {
  for_each = toset(["GET", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"])

  operation_id        = "disallow-${lower(each.key)}-devops"
  api_name            = azurerm_api_management_api.devops.name
  api_management_name = azurerm_api_management.this.name
  resource_group_name = azurerm_resource_group.this.name
  display_name        = "${each.key} /DevOps (ERROR)"
  method              = each.key
  url_template        = "/DevOps"
  description         = "Rejects non-POST HTTP methods with ERROR."
}

resource "azurerm_api_management_api_operation_policy" "disallowed_methods" {
  for_each = azurerm_api_management_api_operation.disallowed_methods

  api_name            = azurerm_api_management_api.devops.name
  api_management_name = azurerm_api_management.this.name
  resource_group_name = azurerm_resource_group.this.name
  operation_id        = each.value.operation_id
  xml_content         = file("${path.module}/apim_method_not_allowed.xml")
}

resource "azurerm_api_management_api_diagnostic" "appinsights" {
  identifier               = "applicationinsights"
  resource_group_name      = azurerm_resource_group.this.name
  api_management_name      = azurerm_api_management.this.name
  api_name                 = azurerm_api_management_api.devops.name
  api_management_logger_id = azurerm_api_management_logger.appinsights.id
  sampling_percentage      = 100
  always_log_errors        = true
}
