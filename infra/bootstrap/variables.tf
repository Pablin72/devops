variable "location" {
  description = "Azure region for the Terraform remote state storage."
  type        = string
  default     = "eastus2"
}

variable "project" {
  description = "Short project prefix used in resource names."
  type        = string
  default     = "nttdevops"
}

variable "tags" {
  description = "Common tags applied to bootstrap resources."
  type        = map(string)
  default = {
    project    = "ntt-devops"
    managed_by = "terraform"
    component  = "tfstate-bootstrap"
  }
}
