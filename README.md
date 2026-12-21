# NTT DevOps Microservice

Microservicio REST en **Python 3.12 (FastAPI)** que expone **exclusivamente** el endpoint `/DevOps`, desarrollado bajo **TDD (Red → Green → Refactor)**, containerizado para ejecutarse en cualquier máquina o proveedor cloud, desplegado en **Azure** con **Terraform** y automatizado mediante **GitHub Actions** (CI/CD + seguridad).

## Arquitectura en Azure (orientada a costos mínimos)

```text
Cliente HTTPS
  └── Azure API Management (Consumption_0 — 1M llamadas/mes gratis)
        • Solo permite POST /DevOps (otros métodos → 405 ERROR)
        • Valida X-Parse-REST-API-Key
        • Valida firma, exp, iss y aud de X-JWT-KWY (<validate-jwt>)
        • Rate limit por IP + inyección de X-Origin-Verify
        └── Azure Container Apps (Envoy ingress HTTPS, KEDA autoscaling)
              • dev:  min_replicas=1, max_replicas=3 (0.25 vCPU / 0.5 GiB)
              • prod: min_replicas=2, max_replicas=5 (≥ 2 nodos balanceados)
              • Probes TCP :8080 (preserva /DevOps como único endpoint HTTP)
              • Validación defensa en profundidad + rotación opcional X-JWT-KWY
              └── Azure Table Storage (usedjtis)
                    • Control atómico anti-replay de jti entre todas las réplicas
                    • Acceso passwordless con User-Assigned Managed Identity
```

Recursos compartidos / observabilidad:
- **Azure Container Registry (`Basic`)**: único ACR compartido entre `dev` y `prod` (*build once, promote many*) con pull vía Managed Identity (`AcrPull`, sin credenciales admin).
- **Log Analytics + Application Insights**: cuota diaria limitada (`0.2 GB/día`) para mantenerse dentro de la capa gratuita.
- **Terraform único para todos los entornos (`infra/app/`)**: la misma infraestructura se despliega tanto en `dev` como en `prod`; el pipeline selecciona automáticamente `dev.tfvars` / `dev.tfstate` (rama `develop`) o `prod.tfvars` / `prod.tfstate` (rama `master` o tag `v*.*.*`), más las variables/secretos (`TF_VAR_*`) del GitHub Environment correspondiente.
- **Terraform remote state**: Azure Storage Account (`Standard_LRS`, versionado y cifrado TLS 1.2) con estado separado por entorno (`dev.tfstate`, `prod.tfstate`).

## Contrato del endpoint `/DevOps`

- **Única ruta expuesta:** `/DevOps` (`/docs`, `/redoc`, `/openapi.json`, `/health`, `/` devuelven `404 ERROR`).
- **Único método permitido:** `POST` (`GET`, `PUT`, `PATCH`, `DELETE`, `HEAD`, `OPTIONS` devuelven `405 ERROR`).
- **Headers requeridos:**
  - `X-Parse-REST-API-Key: ${API_KEY}`
  - `X-JWT-KWY: ${JWT}` (único por transacción; `jti` UUIDv4 validado en store atómico anti-replay)
  - `Content-Type: application/json`
- **Request JSON:**
  ```json
  {
    "message": "This is a test",
    "to": "Juan Perez",
    "from": "Rita Asturia",
    "timeToLifeSec": 45
  }
  ```
- **Response `200 OK`:**
  ```json
  {
    "message": "Hello Juan Perez your message will be sent"
  }
  ```
  Además, la respuesta incluye el header `X-JWT-KWY` con un nuevo JWT único recién emitido (configurable con `ROTATE_JWT_HEADER`).

### Prueba con cURL

```bash
export HOST="<apim-name>.azure-api.net"
export API_KEY="<tu-api-key>"
export JWT_SECRET="<tu-jwt-secret-de-al-menos-32-caracteres>"
JWT=$(python scripts/generate_jwt.py)

curl -X POST \
  -H "X-Parse-REST-API-Key: ${API_KEY}" \
  -H "X-JWT-KWY: ${JWT}" \
  -H "Content-Type: application/json" \
  -d '{"message": "This is a test", "to": "Juan Perez", "from": "Rita Asturia", "timeToLifeSec": 45}' \
  "https://${HOST}/DevOps"
```

## Desarrollo local y comandos `Makefile`

```bash
make install     # Crea .venv con Python 3.12 e instala dependencias + herramientas dev
make test        # Ejecuta pruebas unitarias e integración + cobertura por ramas (>= 90%)
make lint        # Ejecuta ruff check, ruff format --check y mypy --strict
make security    # Ejecuta bandit (SAST), pip-audit (CVEs), reporte de obsoletas y gitleaks
make check       # Ejecuta lint + security + test
make run         # Levanta el servicio localmente en http://localhost:8080
make jwt         # Genera un JWT único (requiere JWT_SECRET en el entorno)
make tf-fmt      # Verifica formato de Terraform
make tf-validate # Valida bootstrap, shared y app (entorno único con dev.tfvars / prod.tfvars)
```

### Ejecución en contenedor (portable a cualquier máquina o nube)

```bash
cp .env.example .env
# Edita DEVOPS_API_KEY y JWT_SECRET (>= 32 caracteres) en .env
docker compose up --build
```

## TDD y Cobertura

El historial de commits refleja explícitamente el ciclo **Red → Green → Refactor**:
1. `test:` pruebas fallando antes de escribir el código de producción (`config`, `schemas`, `token_store`).
2. `feat:` implementación mínima para pasar en verde.
3. `test:` pruebas fallando para `security`, CLI de JWT y contrato HTTP `/DevOps`.
4. `feat:` implementación completa de seguridad, logging JSON estructurado y endpoint único.
5. `test:` / refactor de logging, casos borde y prueba *smoke* E2E post-despliegue.

Resultado actual: **73 pruebas aprobadas** y **99.63% de cobertura por ramas** (gate mínimo en CI: `90%`).

## Pipelines CI/CD (GitHub Actions)

- **[ci.yml](.github/workflows/ci.yml)**: ejecuta `make lint`, `make test` (publica `coverage.xml`), `security` (`bandit`, `pip-audit`, reporte de dependencias obsoletas en Job Summary, `gitleaks`, `trivy config` sobre `infra/`), `terraform validate` y `build` + `trivy image`.
- **[cd.yml](.github/workflows/cd.yml)**: reutiliza `ci.yml`, resuelve entorno y versión, construye/sube imagen inmutable al ACR compartido vía **OIDC**, aplica Terraform (`dev` / `prod`) y ejecuta `make test-smoke` contra `https://${HOST}/DevOps`:
  - Push a `develop` → despliegue automático en **`dev`** (`min_replicas = 1`).
  - Push a `master` → despliegue automático siempre en **`prod`** (`min_replicas = 2`).
  - Push de tag `v*.*.*` → build versionado inmutable y despliegue a **`prod`**.
  - `workflow_dispatch` → ejecución bajo demanda con `environment`, `image_tag` y `skip_build` (despliegue por versión / rollback).
- **[security.yml](.github/workflows/security.yml)**: auditoría semanal programada de CVEs, dependencias obsoletas y secretos.
- **[dependabot.yml](.github/dependabot.yml)**: actualizaciones automáticas semanales para `pip`, `docker`, `terraform` y `github-actions`.

## Guía de conexión con Azure y GitHub

1. **Rama `master` en GitHub:** sube la rama `master`, configúrala como *Default branch* en GitHub (*Settings → General → Default branch*), crea la rama `develop` y elimina `main` si no se usará.
2. **Autenticación local en Azure:**
   ```bash
   az login
   az account show
   ```
3. **Bootstrap de backend remoto `tfstate`:**
   ```bash
   terraform -chdir=infra/bootstrap init
   terraform -chdir=infra/bootstrap apply
   ```
4. **ACR compartido (`infra/shared`):**
   ```bash
   terraform -chdir=infra/shared init \
     -backend-config="resource_group_name=<TFSTATE_RG>" \
     -backend-config="storage_account_name=<TFSTATE_STORAGE_ACCOUNT>" \
     -backend-config="container_name=tfstate" \
     -backend-config="key=shared.tfstate"
   terraform -chdir=infra/shared apply
   ```
5. **OIDC para GitHub Actions (sin client secrets estáticos):**
   ```bash
   ./scripts/bootstrap_azure_oidc.sh Pablin72/devops
   ```
6. **Configuración en GitHub (`Settings → Environments` → crear `dev` y `prod`):**
   - **Secrets** (en `dev` y `prod`):
     - `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`
     - `DEVOPS_API_KEY` (inyecta la API Key de evaluación sin exponerla en el repo público)
     - `JWT_SECRET` (mínimo 32 caracteres aleatorios, p. ej. `openssl rand -hex 32`)
   - **Variables** (en `dev` y `prod`):
     - `TFSTATE_RG`, `TFSTATE_STORAGE_ACCOUNT`, `TFSTATE_CONTAINER` (`tfstate`)
     - `ACR_ID`, `ACR_NAME`, `ACR_LOGIN_SERVER`
     - `APIM_PUBLISHER_EMAIL`
7. **Primer despliegue:** haz push a `develop` (despliega `dev`) y a `master` (despliega `prod` con 2 réplicas detrás de Envoy + APIM). Al terminar, el Job Summary de `deploy` mostrará la URL exacta de `https://${HOST}/DevOps`.
