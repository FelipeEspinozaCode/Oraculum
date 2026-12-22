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
| `ORACULUM_ADMIN_USERS` | vacío | Usuarios con acceso a `/api/internal/metrics` (separados por coma); vacío = deshabilitado |
| `DEEPSEEK_API_KEY` | vacío | Si está vacía se usa el fallback local |
| `ORACULUM_LLM_PROVIDER` | `deepseek` | `deepseek` u `ollama` |
| `OLLAMA_ENABLED` | `false` | Activa el fallback Ollama |
| `ALLOWED_ORIGINS` | localhost:5173/3000 | Orígenes CORS separados por coma |
| `ALLOWED_HOSTS` | localhost,127.0.0.1,testserver | Hosts permitidos |
| `RATE_LIMIT_MAX_REQUESTS` | `60` | Peticiones por ventana e IP |
| `RATE_LIMIT_WINDOW_SECONDS` | `60` | Ventana del rate limit |
| `MAX_DAILY_BUDGET` | `5.0` | Presupuesto diario IA (USD) |
| `DEEPSEEK_TIMEOUT` / `OLLAMA_TIMEOUT` | `20` / `15` | Timeouts en segundos |
| `METRICS_RETENTION_DAYS` | `7` | Retención de métricas persistidas |
| `ENABLE_DOCS` | `true` | Activa/desactiva Swagger y Redoc |
| `ORACULUM_AI_LOG_PATH` | `data/logs/ai_usage.log` | Ruta del log JSONL de IA |
| `ORACULUM_DATABASE_URL` | `sqlite:///<raíz>/oraculum.db` | URL de base de datos |

## Base de datos y sabiduría local

```bash
# Crea tablas y carga 22 arcanos, 12 números y astros/signos (idempotente)
python -m infrastructure.db.setup_db

# Alternativa con migraciones
alembic upgrade head
```

## Arrancar el servidor

```bash
uvicorn api.main:app --reload
```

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

## Seguridad

- Los tokens se envían como `Authorization: Bearer <JWT>`.
- `data/`, `*.log` y `oraculum.db` están fuera de Git.
- `/api/internal/metrics` requiere que el usuario esté listado en
  `ORACULUM_ADMIN_USERS`; por defecto responde `403`.
- CI ejecuta `scripts/check_secrets.py` para bloquear secretos o archivos
  sensibles rastreados por Git.
- La imagen Docker no hornea secretos locales y corre como usuario no-root.
- **Acciones manuales pendientes:** si compartiste el repo antes del 2026-12-20,
  rota las contraseñas de los usuarios locales que aparecían en
  `data/users.json` y la `DEEPSEEK_API_KEY` si estuvo expuesta. Además, purga
  `data/users.json` del historial de Git con `git filter-repo` o BFG y coordina
  el force-push; el archivo sigue presente en commits antiguos.
