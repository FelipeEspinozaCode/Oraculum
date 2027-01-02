# 🔮 Oraculum API

Backend de interpretación mística con FastAPI, SQLAlchemy 2, SQLite y JWT.
Combina Tarot, Astrología y Numerología con un motor simbólico local y un LLM
opcional (DeepSeek u Ollama) con fallback a la base de sabiduría local.

## Requisitos

- Python 3.13
- (Opcional) DeepSeek API Key u Ollama local

## Instalación

```bash
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\activate
# Linux/macOS
# source .venv/bin/activate

pip install -r requirements-dev.txt   # incluye runtime + tests/lint
```

## Configuración (.env)

Copia `.env.example` a `.env` y rellena como mínimo:

```env
ORACULUM_SECRET_KEY=<cadena aleatoria de 32+ caracteres>
DEEPSEEK_API_KEY=<tu_api_key_o_vacío_para_fallback_local>
```

La aplicación rechaza al arrancar valores vacíos, cortos o placeholders conocidos
para `ORACULUM_SECRET_KEY`. Genera una clave con `openssl rand -hex 32`.

Variables principales:

| Variable | Default | Descripción |
|---|---|---|
| `ORACULUM_SECRET_KEY` | — (obligatoria) | Clave JWT aleatoria, mínimo 32 caracteres; rechaza placeholders |
| `ORACULUM_ADMIN_USERS` | vacío | Usuarios con acceso a `/api/internal/metrics` (separados por coma); vacío = deshabilitado y sus nombres quedan reservados en el registro |
| `DEEPSEEK_API_KEY` | vacío | Si está vacía se usa el fallback local |
| `ORACULUM_LLM_PROVIDER` | `deepseek` | `deepseek` u `ollama` |
| `OLLAMA_ENABLED` | `false` | Activa el fallback Ollama |
| `ALLOWED_ORIGINS` | localhost:5173/3000 | Orígenes CORS separados por coma |
| `ALLOWED_HOSTS` | localhost,127.0.0.1,testserver | Hosts permitidos |
| `RATE_LIMIT_MAX_REQUESTS` | `60` | Peticiones por ventana e IP (o por usuario autenticado) |
| `RATE_LIMIT_WINDOW_SECONDS` | `60` | Ventana del rate limit |
| `ORACULUM_RATE_LIMIT_PATH` | — | Opcional: archivo compartido de rate limit entre workers |
| `ORACULUM_MAX_REQUEST_BODY_BYTES` | `65536` | Límite de cuerpo HTTP antes del parseo (413 si se supera) |
| `MAX_DAILY_BUDGET` | `5.0` | Presupuesto diario IA (USD) |
| `DEEPSEEK_COST_PER_1K` / `OLLAMA_COST_PER_1K` | `0.0002` | Tarifa por 1K tokens para contabilizar cada proveedor |
| `ORACULUM_CACHE_MAX_ENTRIES` | `1024` | Máximo de entradas LRU en la caché remota en memoria |
| `DEEPSEEK_TIMEOUT` / `OLLAMA_TIMEOUT` | `20` / `15` | Timeouts en segundos |
| `METRICS_RETENTION_DAYS` | `7` | Retención de métricas persistidas |
| `ENABLE_DOCS` | `true` | Activa/desactiva Swagger y Redoc |
| `ORACULUM_AI_LOG_PATH` | `data/logs/ai_usage.log` | Ruta del log JSONL de IA |
| `ORACULUM_DATABASE_URL` | `sqlite:///<raíz>/oraculum.db` | URL de base de datos |
| `PAYMENTS_PROVIDER` | vacío | Pasarela de pago; vacío o desconocido mantenida fail-closed (`checkout` → `503`, `webhook` → `404`) |

## Base de datos y sabiduría local

```bash
# Crea tablas y carga 22 arcanos, 12 números y astros/signos (idempotente)
python -m infrastructure.db.setup_db

# Migraciones (en producción aplicar siempre Alembic antes de arrancar)
alembic upgrade head
```

La revisión `0002_credits_and_payments` crea el libro de créditos, las reservas,
las órdenes de pago y los eventos de webhook con restricciones únicas en base de
datos para idempotencia. Mientras no se configure un adaptador real en
`services/billing`, no se crean órdenes ni se acreditan créditos.

## Arrancar el servidor

```bash
uvicorn api.main:app --reload --no-proxy-headers
```

Sin `--no-proxy-headers`, Uvicorn confía por defecto en `X-Forwarded-For`
desde loopback; si hay un reverse proxy confiable, configure
`FORWARDED_ALLOW_IPS` con la IP/CIDR del proxy y asegúrese de que el proxy
sobrescriba `X-Forwarded-For`. La imagen Docker fija `FORWARDED_ALLOW_IPS=""`
por defecto para no confiar en esa cabecera.

- Swagger: `http://127.0.0.1:8000/docs` (si `ENABLE_DOCS=true`)
- Health: `GET http://127.0.0.1:8000/health`

## Docker

La imagen no incluye `.env`, `data/`, bases de datos locales, logs ni tests
(ver `.dockerignore`) y se ejecuta con un usuario no-root. Los secretos se
inyectan en runtime:

```bash
docker build -t oraculum .
docker run --rm -p 8000:8000 --env-file .env oraculum
```

## Frontend (Netlify)

El frontend vive en `frontend/` como sitio estático de Next.js (`output: "export"` → `out/`) y consume esta API. No contiene lógica de pagos, créditos ni lecturas: checkout, webhooks y saldo permanecen en FastAPI. El backend debe desplegarse por separado con HTTPS y base de datos persistente.

```bash
cd frontend
npm ci
npm run check
```

- Arquitectura y comandos: [`frontend/README.md`](frontend/README.md).
- Puerta obligatoria antes de desplegar o activar cobros: [`docs/security/FRONTEND-PAYMENTS-GATE.md`](docs/security/FRONTEND-PAYMENTS-GATE.md) y [`docs/security/OWNER-VERIFICATION-CHECKLIST.md`](docs/security/OWNER-VERIFICATION-CHECKLIST.md).

## Tests y lint

```bash
pytest -q
ruff check . --exclude .venv
```

Los tests usan SQLite en memoria, no llaman a la red ni escriben en `oraculum.db`.
El test de integración `tests/workflow/test_full_workflow.py` solo se ejecuta con
`ORACULUM_RUN_INTEGRATION=1` y el servidor arrancado en `http://127.0.0.1:8000`.

## API (resumen)

| Endpoint | Método | Entrada | Salida |
|---|---|---|---|
| `/api/auth/register` | POST | JSON `{username, password}` | `201 {message}` |
| `/api/auth/login` | POST | form `username/password` | `{access_token, token_type, expires_in}` |
| `/api/auth/me` | GET | Bearer | `{username}` |
| `/api/v1/credits/balance` | GET | Bearer | `{balance}` |
| `/api/v1/credits/packs` | GET | — | catálogo de packs y precios |
| `/api/v1/billing/checkout` | POST | Bearer JSON `{pack_id}` + `Idempotency-Key` | `503` sin pasarela; orden y `checkout_url` con adaptador |
| `/api/v1/billing/webhook` | POST | Firma del proveedor | `404` sin pasarela; procesa eventos verificados una sola vez |
| `/api/v1/tarot/analysis` | POST | Bearer JSON `{query, depth}` | interpretación |
| `/api/v1/astrology/analysis` | POST | Bearer JSON `{birth_date, sign, focus, depth}` | interpretación |
| `/api/v1/numerology/analysis` | POST | Bearer JSON `{full_name, birth_date, calculation_type, depth}` | interpretación |
| `/api/v1/history/` | GET | Bearer + filtros | historial paginado |
| `/api/v1/history/{id}` | GET/DELETE | Bearer | lectura / borrado |
| `/api/internal/metrics` | GET | Bearer + admin (`ORACULUM_ADMIN_USERS`) | métricas internas |
| `/health` | GET | — | `{status, version, database}` |

- `depth`: `1` básico, `2` intermedio, `3` profundo. Valores fuera de rango → `422`.
- Login es `application/x-www-form-urlencoded` (no JSON).
- Rate limit excedido → `429` con cabecera `Retry-After`.
- Errores JSON y respuestas exponen `X-Request-ID` para correlación.
- El catálogo de créditos y precios vive en el backend: el frontend solo envía
  `pack_id` y una clave de idempotencia. Los créditos solo se acreditan por un
  webhook verificado o una herramienta administrativa auditada.

## Seguridad

- Los tokens se envían como `Authorization: Bearer <JWT>`.
- `data/`, `*.log` y `oraculum.db` están fuera de Git.
- `/api/internal/metrics` requiere que el usuario esté listado en
  `ORACULUM_ADMIN_USERS`; por defecto responde `403`. Esos usernames no pueden
  registrarse públicamente.
- Los cuerpos HTTP están limitados por `ORACULUM_MAX_REQUEST_BODY_BYTES` antes
  del parseo de FastAPI (respuesta `413`).
- La caché remota está acotada por LRU y las claves incluyen endpoint,
  principal, contexto y consulta; borrar una lectura invalida la caché.
- El presupuesto IA usa reservas atómicas con lock de archivo y contabiliza
  todos los proveedores (DeepSeek y Ollama); las llamadas bloqueantes de los
  motores y la BD se ejecutan fuera del event loop.
- El access log de Uvicorn redacta la query string (`?<redacted>`) para no
  registrar filtros privados del historial.
- CI ejecuta `scripts/check_secrets.py --history` con permisos mínimos de
  `GITHUB_TOKEN`, checkout sin credenciales persistentes y actions fijadas por
  SHA.
- La imagen Docker no hornea secretos locales, excluye sidecars SQLite
  (`*-wal`, `*-shm`, `*-journal`) y corre como usuario no-root.
- **Acciones manuales pendientes:** si compartiste el repo antes del 2026-12-20,
  rota las contraseñas de los usuarios locales que aparecían en
  `data/users.json` y la `DEEPSEEK_API_KEY` si estuvo expuesta. Además, purga
  `data/users.json` del historial de Git con `git filter-repo` o BFG y coordina
  el force-push; el archivo sigue presente en commits antiguos. El escáner
  `--history` detecta blobs históricos: el blob legado conocido está en
  `scripts/secret-scan-baseline.json` solo para permitir CI mientras se completa
  la rotación y purga; elimina esa entrada al purgar el historial y no agregues
  nuevas entradas de baseline.
