# Plan de reparación de Oraculum

> **Documento de trabajo para agentes de IA.** Leer completo antes de tocar código.
> Actualizar el estado de cada paso al terminarlo. Si el contexto se agota, el siguiente
> agente debe poder continuar desde aquí sin re-auditar todo.

## Protocolo de trabajo

1. Leer este archivo y la sección **Estado actual**.
2. Tomar el primer paso con estado `[ ]` (pendiente) en orden P0 → P1 → P2.
3. Implementar el paso completo, incluida su verificación.
4. Marcar `[x]` solo si la verificación pasa; si falla, dejar `[~]` y anotar el error.
5. Añadir una línea en **Registro de progreso** con fecha, paso y resultado.
6. No cambiar el contrato de la API sin actualizar la sección **Contrato actual**.
7. No borrar datos de usuario (`oraculum.db`, `data/`) sin confirmación.

Estados: `[ ]` pendiente · `[~]` en curso/bloqueado · `[x]` terminado y verificado.

## Estado actual

- **Fecha de auditoría:** 2026-12-20
- **Fase en curso:** Fase 3 (frontend) — P0/P1/P2 completados
- **Siguiente paso:** `P3-01` (frontend MVP, pendiente de confirmación de stack)
- **Base:** FastAPI + SQLAlchemy 2 + SQLite + JWT. Frontend aún no existe.
- **Entorno Windows/PowerShell**, venv en `.venv`.

## Comandos de verificación

```powershell
# Importación de la app
.\.venv\Scripts\python.exe -c "import api.main; print('api.main OK')"

# Tests rápidos (sin integración)
.\.venv\Scripts\python.exe -m pytest -q

# Lint
.\.venv\Scripts\ruff.exe check . --exclude .venv

# Arranque local
.\.venv\Scripts\uvicorn.exe api.main:app --reload
```

## Contexto mínimo del proyecto

- Entrada: `api/main.py` (`uvicorn api.main:app`).
- Auth: `api/auth/*`; login es **form-urlencoded** (`username`, `password`), no JSON.
- Endpoints: `/api/auth/*`, `/api/v1/{tarot,astrology,numerology}/analysis`, `/api/v1/history/`.
- Motores: `services/engines/*`; registro en `services/engines/registry.py`.
- Orquestador: `services/oracle_service.py` (motor → intérprete simbólico → LLM → fallback SQL → persistencia).
- LLM: `ai/llm/*` (DeepSeek primario, Ollama opcional, fallback local).
- DB: `infrastructure/db/database.py`; modelos en `infrastructure/db/models/`.
- Conocimiento: `scripts/seed_wisdom.py` (22 arcanos, 12 números, astros/signos).
- Tests: `tests/engines/*`, `tests/security/*`, `tests/workflow/*` (integración).

## Contrato actual (no romper sin actualizar)

| Endpoint | Método | Entrada | Salida |
|---|---|---|---|
| `/api/auth/register` | POST | JSON `{username, password}` | `201 {message}` |
| `/api/auth/login` | POST | form `username/password` | `{access_token, token_type, expires_in}` |
| `/api/auth/me` | GET | Bearer | `{username}` |
| `/api/v1/tarot/analysis` | POST | Bearer JSON `{query, depth}` | `{domain, depth, semantic, narrative, owner_id, created_at}` |
| `/api/v1/astrology/analysis` | POST | Bearer JSON `{birth_date, sign, focus, depth}` | igual |
| `/api/v1/numerology/analysis` | POST | Bearer JSON `{full_name, birth_date, calculation_type, depth}` | igual |
| `/api/v1/history/` | GET | Bearer + filtros query | `{status, user_id, count, total, skip, limit, items}` |
| `/api/v1/history/{id}` | GET/DELETE | Bearer | lectura / confirmación |
| `/health` | GET | — | `{status, version, database}` |

`depth`: `1` básico, `2` intermedio, `3` profundo. Valores fuera de rango → `422`.

## Fase 0 — P0 (bloqueantes)

### [x] P0-01 · Rate limit: devolver 429 real y no romper CORS/preflight

- **Archivos:** `api/main.py`, `services/security/rate_limiter.py`, `infrastructure/config.py`.
- **Problema:** `HTTPException` dentro de `BaseHTTPMiddleware` produce `500`; el middleware
  exterior elimina cabeceras CORS y cuenta `OPTIONS`/`/docs`.
- **Cambios:**
  - Devolver `JSONResponse(status_code=429, content={"detail": ...}, headers={"Retry-After": ...})`.
  - Eximir `OPTIONS`, `HEAD`, `/`, `/health`, `/docs`, `/redoc`, `/openapi.json`, `/favicon.ico`, `/assets/*`.
  - Reordenar middleware: CORS debe ser el más externo; rate limit dentro.
  - Límite configurable (`RATE_LIMIT_MAX_REQUESTS`, `RATE_LIMIT_WINDOW_SECONDS`).
- **Verificación:** 3+ peticiones con límite bajo → `429` y cabecera `Retry-After`;
  `OPTIONS` no consume cuota; respuesta 429 conserva `Access-Control-Allow-Origin`.

### [x] P0-02 · Profundidad inválida → 422, no 500

- **Archivos:** `api/v1/endpoints/{tarot,astrology,numerology}.py`, `api/v1/endpoints/common.py`.
- **Cambios:** validar `depth` con Pydantic (`Field(ge=1, le=3)`) en los tres request models;
  helper `depth_enum()` que devuelve `422` si algo se escapa. Eliminar el fallback silencioso de Tarot.
- **Verificación:** `depth: 99` en los tres endpoints → `422`, nunca `500`.

### [x] P0-03 · Reparar o eliminar módulos que no importan

- **Archivos:** `services/resilience/cache.py`, `services/remote/*`,
  `services/config/{remote_engines,plugin_loader,engine_loader}.py`,
  `plugins/runes_engine.py`, `api/internal/metrics_router.py`,
  `infrastructure/persistence/memory.py`, `services/persistence/reading_repository.py`,
  `ai/llm/management/provider_router.py`.
- **Cambios:**
  - `cache.py`: usar `MetricsCollector` (ya existente) en vez de `MetricsRegistry` inexistente.
  - `remote`: firmas `interpret(query, depth, context=None)`, subclase de `BaseEngine`, cache por consulta.
  - `remote_engines`: registrar solo si hay URL en entorno; nunca sobrescribir motores core por defecto.
  - `runes_engine`: usar `OracleDomain.RUNES` y `SemanticResult`.
  - `metrics_router`: reescribir con `get_current_user`, `MetricsCollector` y `MetricsModel`; montar en `/api`.
  - Eliminar los dos repositorios en memoria duplicados y `provider_router.py`.
- **Verificación:** importar cada módulo reparado sin error; `discover_engines()` no lanza.

### [x] P0-04 · Cablear el descubrimiento de motores/plugins

- **Archivos:** `api/main.py`, `services/engines/discovery.py`, `services/config/plugin_loader.py`.
- **Cambios:** llamar `discover_engines()` en el `lifespan` con `try/except`; aislar errores por plugin;
  cargar solo módulos `*_engine` en `engine_loader`; no registrar remotos sin configuración.
- **Verificación:** arrancar la app y comprobar que Tarot sigue siendo el motor core.

### [x] P0-05 · Eliminar/reescribir `ProviderRouter`

- **Archivo:** `ai/llm/management/provider_router.py`.
- **Cambios:** eliminar (no se usa) o reescribir con `get_llm_client`, `async/await` y sin
  `SymbolicInterpreter.get_prediction`. Preferido: eliminar y dejar `OracleService` como orquestador único.
- **Verificación:** `grep` sin referencias; import de la app OK.

### [x] P0-06 · Observabilidad y caché semántica coherentes

- **Archivos:** `ai/llm/observability/metrics.py`, `ai/llm/observability/telemetry.py`,
  `ai/llm/cache/semantic_cache.py`, `services/resilience/cache.py`.
- **Cambios:** implementar en `MetricsCollector`: `inc_provider`, `inc_cache_hit`, `inc_cache_miss`,
  `inc_fallback`, `record_tokens`, `record_error`, `reset`; incluirlos en `get_snapshot()`.
- **Verificación:** `SemanticCache().get(...)` y `SimpleCache().get(...)` no lanzan.

### [x] P0-07 · Tests: aislar, no gastar tokens ni tocar la DB real

- **Archivos:** `tests/conftest.py` (nuevo), `pyproject.toml` (nuevo),
  `tests/engines/test_oracle_service.py`, `tests/engines/test_engine_registry.py`,
  `tests/workflow/test_full_workflow.py`, `tests/api/test_contract.py` (nuevo).
- **Cambios:**
  - `conftest.py`: `ORACULUM_SECRET_KEY` de prueba, `DEEPSEEK_API_KEY=""`,
    `OLLAMA_ENABLED=false`, DB SQLite en memoria, override de `get_db`, `TestClient`.
  - `test_oracle_service`: LLM falso async y `interpreter.interpret` monkeypatcheado; sin red.
  - `test_engine_registry`: fixture que restaura `EngineRegistry._engines`.
  - Workflow: `pytestmark = pytest.mark.integration` + skip salvo `ORACULUM_RUN_INTEGRATION=1`.
  - Añadir tests de 429, 422, `/health`, auth y `/me`.
- **Verificación:** `pytest -q` pasa sin servidor externo, sin red y sin escribir en `oraculum.db`.

### [x] P0-08 · Normalizar `requirements.txt` a UTF-8

- **Archivo:** `requirements.txt`.
- **Cambios:** convertir de UTF-16 LE con BOM a UTF-8 sin BOM; conservar dependencias.
- **Verificación:** `python -c "open('requirements.txt', encoding='utf-8').read()"` sin error.

### [x] P0-09 · Sacar credenciales de Git

- **Archivo:** `data/users.json` (trackeado desde `145f102`).
- **Cambios:** `git rm --cached data/users.json`; añadir `ai_usage.log` y `*.log` a `.gitignore`;
  documentar rotación de contraseñas. No reescribir historial sin confirmación explícita.
- **Verificación:** `git ls-files | findstr users.json` no devuelve nada.

## Fase 1 — P1 (seguridad y fiabilidad)

### [x] P1-01 · CORS y hosts seguros
- `infrastructure/config.py`: `ALLOWED_ORIGINS` y `ALLOWED_HOSTS` desde entorno.
- `api/main.py`: `allow_credentials=False` (Bearer), `TrustedHostMiddleware`.
- Verificación: origen no permitido no recibe `Access-Control-Allow-Origin`.

### [x] P1-02 · Endurecer autenticación
- `api/auth/models.py`: usuario 3–50, patrón, password 8–72.
- `api/auth/routes.py`: 201 en registro, 409 duplicado, logs sin `print`, error genérico en login,
  `expires_in` en la respuesta, `/api/auth/me`.
- `api/auth/security.py`: `iat` en el JWT; validar longitud de `SECRET_KEY`.
- Verificación: tests de registro/login/me y usuario inválido.

### [x] P1-03 · Prompt injection y coste
- `services/oracle_service.py`: usar `ai/prompts/*`, system prompt, delimitar `<<<consulta>>>`,
  truncar a 2000 caracteres, `max_tokens` configurable.
- `ai/prompts/*`: incluir la consulta del usuario en todos los builders.
- Verificación: la consulta no se interpola como instrucción; el prompt contiene delimitadores.

### [x] P1-04 · Timeouts y fallback controlado
- `infrastructure/config.py`: `DEEPSEEK_TIMEOUT`, `OLLAMA_TIMEOUT`, `OLLAMA_ENABLED`.
- `ai/llm/factory.py`, `ai/llm/providers/*`: aplicar timeout/modelo/max_tokens.
- `services/oracle_service.py`: no crear Ollama si está deshabilitado; circuit breaker compartido.
- Verificación: sin DeepSeek y sin Ollama, el fallback SQL responde rápido.

### [x] P1-05 · Presupuesto robusto
- `ai/llm/budget.py`: ruta absoluta, lock, escritura atómica, reset diario persistido, log correcto.
- `ai/llm/management/cost_control.py`: coste desde settings.
- Verificación: dos `record_cost` concurrentes no corrompen el JSON.

### [x] P1-06 · Una sola base de datos
- `infrastructure/db/session.py`: reexportar `engine`/`SessionLocal` de `database.py`.
- `ai/interpreters/symbolic.py`, `scripts/seed_wisdom.py`, `infrastructure/db/setup_db.py`: usar la misma sesión.
- Verificación: `SymbolicInterpreter` y la app apuntan al mismo archivo desde cualquier CWD.

### [x] P1-07 · Completar conocimiento y seed único
- `scripts/seed_wisdom.py`: añadir Mercurio, Venus, Marte, Jupiter, Saturno, Urano, Neptuno, Pluton.
- `infrastructure/db/setup_db.py`: crear tablas y delegar en `seed_wisdom()`; añadir `scripts/__init__.py`.
- Verificación: la DB tiene los 7 planetas del motor y 22 arcanos; el seed es idempotente.

### [x] P1-08 · Astrología y numerología usan los datos del usuario
- `services/oracle_service.py`: añadir `context` y pasarlo a los motores.
- `services/engines/base.py` y los tres motores: firma `interpret(query, depth, context=None)`.
- `astrology_engine`: usar `sign`, `focus`, `birth_date`.
- `numerology_engine`: calcular camino de vida desde la fecha y número de expresión desde el nombre;
  no sumar la plantilla del endpoint.
- Verificación: dos fechas/nombres distintos producen símbolos distintos; tests unitarios.

### [x] P1-09 · Historial completo
- `services/persistence/db_reading_repository.py`: filtros, paginación, conteo, get por id y delete.
- `api/history/routes.py` + `api/history/schemas.py`: response models, `GET /{id}`, `DELETE /{id}`.
- Verificación: aislamiento por usuario; 404 para lectura ajena; filtros funcionan.

### [x] P1-10 · Métricas reales y retención
- Middleware de métricas: `active_requests`, `error_count`.
- `services/observability/metrics_persistence.py`: purgar por `METRICS_RETENTION_DAYS`.
- Montar `/api/internal/metrics` protegido.
- Verificación: una petición incrementa y decrementa `active_requests`; no crece sin límite.

### [x] P1-11 · Migraciones Alembic
- Crear `alembic.ini` y `alembic/` con `env.py` apuntando a `Base.metadata`.
- Generar migración inicial; documentar `alembic upgrade head`.
- Verificación: `alembic upgrade head` sobre DB vacía crea el esquema.

### [x] P1-12 · SQLite concurrente
- `infrastructure/db/database.py`: `timeout=30`, `PRAGMA journal_mode=WAL`, `busy_timeout`, `foreign_keys`.
- Verificación: scheduler + peticiones simultáneas sin `database is locked`.

### [x] P1-13 · Timestamps con zona
- `reading_model.py`, `metrics_model.py`: `DateTime(timezone=True)`.
- Serializar timestamps naive como UTC en los response models.
- Verificación: la API devuelve ISO-8601 con offset/Z.

### [x] P1-14 · No filtrar errores internos
- `api/v1/endpoints/*`: log interno + error genérico (`502`/`500`), `UnsupportedOracleDomainError` → `400`.
- Verificación: un fallo del LLM no expone trazas ni rutas.

### [x] P1-15 · Higiene operativa
- `/health` con check de DB; cabeceras de seguridad; `X-Request-ID`; docs desactivables.
- Verificación: `/health` responde; cabeceras presentes; `ENABLE_DOCS=false` oculta Swagger.

### [x] P1-16 · README y `.env.example`
- Corregir `SECRET_KEY` → `ORACULUM_SECRET_KEY`; documentar seed, tests, variables nuevas y límites.
- Verificación: un clon nuevo puede arrancar siguiendo el README.

## Fase 2 — P2 (arquitectura y mantenibilidad)

### [x] P2-01 · Eliminar duplicados y código muerto restante
- Repositorios en memoria, `decorators.py` duplicado, schemas sin usar, prompts/caché sin conectar.
- Verificación: `ruff` sin imports muertos; `grep` sin referencias rotas.

### [x] P2-02 · Contrato de motores consistente
- `BaseEngine` y remotos con la misma firma y tipos; registrar instancias correctamente.
- Verificación: `mypy`/tests de contrato.

### [x] P2-03 · Inyección de dependencias y singletons
- `OracleService` no debe construir clientes por petición; reutilizar registry, intérprete y LLM.
- Verificación: benchmark simple de latencia y tests.

### [x] P2-04 · Dependencias y tooling
- Separar `requirements-dev.txt`; quitar `anthropic`, `openai`, `google-*`, `graphviz` de producción
  si no se usan; evitar `google-auth==...dev0`.
- Añadir `pyproject.toml` (ruff/pytest), CI, Dockerfile, LICENSE y `.editorconfig`.
- Verificación: instalación limpia y `ruff check` en verde.

### [x] P2-05 · `ai_usage.log` fuera del CWD
- Ruta configurable dentro de `data/logs/`; añadir a `.gitignore`.
- Verificación: el archivo se crea en la ruta esperada.

### [x] P2-06 · Reparar `scripts/test_fallback.py`
- Variables de entorno antes de importar settings; acceder a atributos del modelo, no a claves.
- Verificación: el script corre y muestra el fallback SQL.

### [x] P2-07 · `diagramas/diagrama.py` no destructivo
- Borrar solo los PNG/SVG correspondientes a los `.gv` existentes.
- Verificación: no elimina imágenes ajenas.

## Fase 3 — Frontend (después de P0/P1)

### [ ] P3-01 · Frontend MVP
- Vite + React + TS + Tailwind; landing, login/registro, 3 consultas, resultado e historial;
  español; estética mística oscura; cliente API tipado; manejo de 401/429/422.
- Verificación: flujo completo contra la API local.

## Registro de progreso

| Fecha | Paso | Resultado | Notas |
|---|---|---|---|
| 2026-12-20 | Auditoría inicial | completada | P0/P1/P2 identificados; sin cambios de código |
| 2026-12-20 | P0-01..P0-09 | completados | Rate limit 429 + Retry-After, CORS externo, depth 422, módulos reparados, discovery en lifespan, observabilidad, tests aislados (25 passed, 1 skipped), requirements UTF-8, `data/users.json` fuera de Git |
| 2026-12-20 | P1-01..P1-16 | completados | Auth endurecida + /me, prompts delimitados, timeouts/fallback, budget atómico, DB única, seed 22 astros, motores con contexto, historial completo, métricas con retención, Alembic (0001_initial verificada en DB vacía), WAL, timestamps UTC, errores genéricos, health/headers/request-id/docs, README y .env.example |
| 2026-12-20 | P2-01..P2-07 | completados | Duplicados eliminados, firma BaseEngine con context, clientes LLM cacheados, requirements-dev + Dockerfile + CI + LICENSE + .editorconfig, `ai_usage.log` en `data/logs/`, `test_fallback.py` reparado, `diagrama.py` no destructivo. `pytest -q`: 25 passed, 1 skipped; `ruff check`: All checks passed |
