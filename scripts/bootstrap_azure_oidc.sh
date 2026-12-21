#!/usr/bin/env bash
set -euo pipefail

# Creates an Entra ID App Registration + Federated Credentials so GitHub Actions
# authenticates to Azure via OIDC (zero static client secrets).
# Usage:
#   ./scripts/bootstrap_azure_oidc.sh <GITHUB_OWNER>/<GITHUB_REPO> [APP_NAME]

GITHUB_REPO="${1:?Usage: $0 <owner>/<repo> [app-name]}"
APP_NAME="${2:-gh-actions-ntt-devops}"

SUBSCRIPTION_ID="$(az account show --query id -o tsv)"
TENANT_ID="$(az account show --query tenantId -o tsv)"

echo "==> Using Subscription: ${SUBSCRIPTION_ID} (Tenant: ${TENANT_ID})"

APP_ID="$(az ad app list --display-name "${APP_NAME}" --query '[0].appId' -o tsv)"
if [[ -z "${APP_ID}" ]]; then
  APP_ID="$(az ad app create --display-name "${APP_NAME}" --query appId -o tsv)"
  echo "==> Created App Registration: ${APP_ID}"
else
  echo "==> Reusing existing App Registration: ${APP_ID}"
fi

az ad sp create --id "${APP_ID}" >/dev/null 2>&1 || true

# Grant Contributor on subscription so Terraform can manage dev/prod/shared RGs
# and User Access Administrator so Terraform can assign AcrPull / Table Contributor RBAC.
for ROLE in "Contributor" "User Access Administrator"; do
  az role assignment create \
    --assignee "${APP_ID}" \
    --role "${ROLE}" \
    --scope "/subscriptions/${SUBSCRIPTION_ID}" >/dev/null
done

create_fed_cred() {
  local name="$1"
  local subject="$2"
  if az ad app federated-credential list --id "${APP_ID}" --query "[?name=='${name}'].name" -o tsv | grep -q .; then
    echo "    Federated credential '${name}' already exists."
    return
  fi
  az ad app federated-credential create \
    --id "${APP_ID}" \
    --parameters "{
      \"name\": \"${name}\",
      \"issuer\": \"https://token.actions.githubusercontent.com\",
      \"subject\": \"${subject}\",
      \"description\": \"GitHub Actions OIDC (${subject})\",
      \"audiences\": [\"api://AzureADTokenExchange\"]
    }" >/dev/null
  echo "    Created federated credential '${name}' (${subject})."
}

create_fed_cred "github-env-dev" "repo:${GITHUB_REPO}:environment:dev"
create_fed_cred "github-env-prod" "repo:${GITHUB_REPO}:environment:prod"
create_fed_cred "github-branch-master" "repo:${GITHUB_REPO}:ref:refs/heads/master"
create_fed_cred "github-branch-develop" "repo:${GITHUB_REPO}:ref:refs/heads/develop"

echo ""
echo "==> Save these as GitHub repository/environment variables or secrets:"
echo "    AZURE_CLIENT_ID=${APP_ID}"
echo "    AZURE_TENANT_ID=${TENANT_ID}"
echo "    AZURE_SUBSCRIPTION_ID=${SUBSCRIPTION_ID}"
