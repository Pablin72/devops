variable "location" {
  description = "Azure region for prod resources."
  type        = string
  default     = "eastus2"
}

variable "project" {
  description = "Short project prefix."
  type        = string
  default     = "nttdevops"
}

variable "acr_id" {
  description = "Shared Azure Container Registry resource ID."
  type        = string
}

variable "acr_login_server" {
  description = "Shared Azure Container Registry login server."
  type        = string
}

variable "image_tag" {
  description = "Immutable container image tag to deploy."
  type        = string
}

variable "devops_api_key" {
  description = "API key for X-Parse-REST-API-Key header."
  type        = string
  sensitive   = true
}

variable "jwt_secret" {
  description = "HS256 signing secret (>= 32 chars) for X-JWT-KWY."
  type        = string
  sensitive   = true
}

variable "publisher_email" {
  description = "Publisher email required by Azure API Management."
  type        = string
}
