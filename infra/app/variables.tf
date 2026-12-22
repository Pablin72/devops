variable "environment" {
  description = "Deployment environment name (e.g. dev, prod)."
  type        = string
}

variable "project" {
  description = "Short project prefix used in resource names."
  type        = string
  default     = "nttdevops"
}

variable "location" {
  description = "Azure region for environment resources."
  type        = string
  default     = "eastus2"
}

variable "acr_id" {
  description = "Resource ID of the shared Azure Container Registry."
  type        = string
}

variable "acr_login_server" {
  description = "Login server URL of the shared Azure Container Registry."
  type        = string
}

variable "container_app_environment_id" {
  description = "Resource ID of the shared Azure Container App Environment (Azure Free Trial allows 1 globally)."
  type        = string
}

variable "image_name" {
  description = "Container image repository name in ACR."
  type        = string
  default     = "devops-service"
}

variable "image_tag" {
  description = "Immutable container image tag to deploy."
  type        = string
}

variable "min_replicas" {
  description = "Minimum Container App replicas (dev=1, prod>=2)."
  type        = number
  validation {
    condition     = var.min_replicas >= 1
    error_message = "min_replicas must be at least 1."
  }
}

variable "max_replicas" {
  description = "Maximum Container App replicas for KEDA HTTP autoscaling."
  type        = number
  default     = 5
}

variable "concurrent_requests_threshold" {
  description = "Concurrent HTTP requests per replica before scaling out."
  type        = number
  default     = 20
}

variable "cpu" {
  description = "vCPU allocated per Container App replica."
  type        = number
  default     = 0.25
}

variable "memory" {
  description = "Memory allocated per Container App replica."
  type        = string
  default     = "0.5Gi"
}

variable "devops_api_key" {
  description = "API key expected in X-Parse-REST-API-Key header."
  type        = string
  sensitive   = true
}

variable "jwt_secret" {
  description = "HS256 signing secret (>= 32 chars) used to validate X-JWT-KWY."
  type        = string
  sensitive   = true
  validation {
    condition     = length(var.jwt_secret) >= 32
    error_message = "jwt_secret must be at least 32 characters long."
  }
}

variable "jwt_issuer" {
  description = "Expected JWT issuer (iss) claim."
  type        = string
  default     = "devops-service"
}

variable "jwt_audience" {
  description = "Expected JWT audience (aud) claim."
  type        = string
  default     = "devops-clients"
}

variable "jwt_ttl_seconds" {
  description = "TTL in seconds for rotated outbound JWT headers."
  type        = number
  default     = 300
}

variable "rotate_jwt_header" {
  description = "Whether the service returns a fresh X-JWT-KWY header on POST /DevOps."
  type        = bool
  default     = true
}

variable "log_level" {
  description = "Python structured logging level."
  type        = string
  default     = "INFO"
}

variable "publisher_name" {
  description = "Publisher name required by Azure API Management."
  type        = string
  default     = "NTT DevOps Service"
}

variable "publisher_email" {
  description = "Publisher email required by Azure API Management."
  type        = string
}

variable "apim_purge_soft_delete_on_destroy" {
  description = "Purge APIM soft-delete on destroy (true for dev, false for prod)."
  type        = bool
  default     = false
}

variable "tags" {
  description = "Additional tags applied to environment resources."
  type        = map(string)
  default     = {}
}
