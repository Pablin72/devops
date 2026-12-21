variable "location" {
  description = "Azure region for shared container registry."
  type        = string
  default     = "eastus2"
}

variable "project" {
  description = "Short project prefix used in resource names."
  type        = string
  default     = "nttdevops"
}

variable "tags" {
  description = "Common tags applied to shared resources."
  type        = map(string)
  default = {
    project    = "ntt-devops"
    managed_by = "terraform"
    component  = "shared-acr"
  }
}
