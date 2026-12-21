# NTT DevOps Microservice

Microservicio REST en **Python 3.12 (FastAPI + Pydantic v2)** que expone **exclusivamente** el endpoint `/DevOps`, desarrollado bajo **TDD (Red → Green → Refactor)**, containerizado con **Docker** para ejecutarse en cualquier máquina o proveedor de nube, con infraestructura como código en **Terraform** y pipelines automatizados en **GitHub Actions**.

## Características principales

- **Único endpoint expuesto:** `/DevOps` (`/docs`, `/redoc`, `/openapi.json`, `/health` y cualquier otra ruta devuelven `404 ERROR`).
- **Único método HTTP permitido:** `POST` (`GET`, `PUT`, `PATCH`, `DELETE`, `HEAD` y `OPTIONS` devuelven `405 ERROR`).
- **Seguridad:**
  - Validación de API Key mediante el header `X-Parse-REST-API-Key` con comparación en tiempo constante (`hmac.compare_digest`).
  - Validación de JWT (`X-JWT-KWY`, HS256, claims `jti`, `iat`, `exp`, `iss`, `aud`).
  - Control atómico anti-replay por `jti` (en memoria para ejecución local y preparado para Azure Table Storage en entornos con múltiples réplicas).
  - Rotación opcional de un nuevo JWT único en el header `X-JWT-KWY` de cada respuesta exitosa (`ROTATE_JWT_HEADER`).
  - Configuración 100% por variables de entorno (sin secretos hardcodeados en el código).
- **Observabilidad:** logs estructurados en JSON hacia `stdout` sin exponer headers ni credenciales.
- **Portabilidad:** imagen Docker multi-stage con usuario no-root (`appuser`), puerto `8080` y `docker-compose.yml`.

## Contrato del endpoint `/DevOps`

- **URL:** `POST /DevOps`
- **Headers requeridos:**
  - `X-Parse-REST-API-Key: <API_KEY>`
  - `X-JWT-KWY: <JWT>` (único por transacción)
  - `Content-Type: application/json`
- **Body JSON:**
  ```json
  {
    "message": "This is a test",
    "to": "Juan Perez",
    "from": "Rita Asturia",
    "timeToLifeSec": 45
  }
  ```
- **Respuesta `200 OK`:**
  ```json
  {
    "message": "Hello Juan Perez your message will be sent"
  }
  ```

## Estructura del repositorio

```text
.
├── src/devops_service/      # Código fuente del microservicio (config, schemas, security, token_store, logging, main)
├── scripts/                 # Utilidad CLI generate_jwt.py para emitir JWT únicos
├── tests/
│   ├── unit/                # Pruebas unitarias aisladas
│   ├── integration/         # Pruebas de contrato HTTP y concurrencia anti-replay
│   └── smoke/               # Pruebas E2E post-despliegue
├── infra/                   # Infraestructura como código (Terraform)
│   ├── bootstrap/           # Backend remoto de estado
│   ├── shared/              # Registro de contenedores compartido
│   └── app/                 # Stack único parametrizado por entorno (dev.tfvars / prod.tfvars)
├── .github/workflows/       # Pipelines CI, CD y auditoría de seguridad programada
├── Dockerfile               # Contenedor multi-stage no-root
├── docker-compose.yml       # Ejecución local en contenedor
├── pyproject.toml           # Dependencias y configuración de ruff, mypy, pytest y bandit
└── Makefile                 # Comandos unificados para desarrollo, pruebas y seguridad
```

## Cómo probarlo en local

### Opción 1: Python + `Makefile`

Requisitos: **Python 3.12+**.

1. **Instalar dependencias:**
   ```bash
   make install
   ```
2. **Configurar variables de entorno locales:**
   ```bash
   cp .env.example .env
   ```
   Edita `.env` y define:
   - `DEVOPS_API_KEY`: la API Key esperada en `X-Parse-REST-API-Key`.
   - `JWT_SECRET`: clave secreta de al menos **32 caracteres** (puedes generar una con `openssl rand -hex 32`).
3. **Levantar el microservicio:**
   ```bash
   make run
   ```
4. **Probar con `cURL` (en otra terminal):**
   ```bash
   set -a && source .env && set +a
   JWT=$(make --no-print-directory jwt)

   curl -i -X POST \
     -H "X-Parse-REST-API-Key: ${DEVOPS_API_KEY}" \
     -H "X-JWT-KWY: ${JWT}" \
     -H "Content-Type: application/json" \
     -d '{"message": "This is a test", "to": "Juan Perez", "from": "Rita Asturia", "timeToLifeSec": 45}' \
     http://localhost:8080/DevOps
   ```
   - Reutilizar el mismo `JWT` devuelve `409 Conflict` con cuerpo `ERROR`.
   - Enviar cualquier método distinto a `POST` (por ejemplo `GET`, `PUT`, `DELETE`) devuelve `405 Method Not Allowed` con cuerpo `ERROR`.
   - Consultar cualquier otra ruta (`/`, `/docs`, `/health`, etc.) devuelve `404 Not Found` con cuerpo `ERROR`.

### Opción 2: Docker Compose

Requisitos: **Docker** y **Docker Compose**.

```bash
cp .env.example .env
# Define DEVOPS_API_KEY y JWT_SECRET (>= 32 caracteres) en .env
docker compose up --build
```

El servicio quedará disponible en `http://localhost:8080/DevOps` y puede probarse con el mismo comando `cURL` de arriba.

## Comandos de calidad, pruebas y seguridad

```bash
make test         # Pruebas unitarias e integración + cobertura por ramas (mínimo 90%)
make lint         # Análisis estático (ruff check, ruff format --check y mypy --strict)
make security     # SAST (bandit), CVEs en dependencias (pip-audit), dependencias obsoletas y gitleaks
make check        # Ejecuta lint, security y test en secuencia
make tf-fmt       # Verifica el formato de los archivos Terraform
make tf-validate  # Valida la sintaxis de Terraform
```

## TDD y cobertura

El desarrollo siguió ciclos incrementales **Red → Green → Refactor** reflejados en el historial de Git (`test:` fallando → `feat:` pasando → `refactor:`):

- **73 pruebas automatizadas** (unitarias e integración).
- **99.63% de cobertura por ramas** (umbral mínimo obligatorio en CI: `90%`).

## Resumen de pipelines CI/CD

- **CI (`ci.yml`):** se ejecuta en Pull Requests (y reutilizado una sola vez por `cd.yml` tras el merge); valida `make lint`, `make test` (genera `coverage.xml`), etapa de seguridad (`bandit`, `pip-audit`, reporte de dependencias obsoletas, `gitleaks` y `trivy config`), validación de Terraform y build + escaneo de la imagen Docker con `trivy image`.
- **CD (`cd.yml`):** se ejecuta en merges a `develop` (entorno `dev`, `min_replicas = 1`), `master` (entorno `prod`, `min_replicas = 2`), tags semánticos `v*.*.*` y ejecuciones bajo demanda (`workflow_dispatch`). Construye la imagen una sola vez por hash de contenido y promueve la misma imagen entre entornos usando el stack único `infra/app/`.
- **Seguridad programada (`security.yml`) y Dependabot:** auditorías semanales de vulnerabilidades, dependencias obsoletas y filtración de secretos.
