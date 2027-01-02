# Checklist de acciones humanas y verificación read-only — Oraculum run-2

Estas tareas las ejecuta el propietario con acceso autorizado. **No** son hallazgos confirmados y **no** tienen severidad asignada. No enviar tráfico de prueba a endpoints desplegados, no pegar contraseñas/API keys/JWT secrets en chats o tickets, y redactar tokens/hashes antes de compartir logs o configuraciones.

Los seis leads `needs_validation` y sus planes completos están en `NEEDS-VALIDATION.md`.

---

## A. Purga de GitHub y residual externo

- [ ] Enviar el ticket a GitHub Support usando `GITHUB-SUPPORT-REQUEST.md`.
- [ ] Guardar número de ticket y fecha de envío.
- [ ] Tras confirmación de GitHub, comprobar que las URLs del commit/blob antiguo (`145f102...`, `01fbfa09...`, `data/users.json`) ya no devuelven contenido.
- [ ] Revisar forks, pull requests, tags, releases, cachés y clones del propietario; retirar copias que conserven el blob legado.
- [ ] Mantener el espejo de respaldo local fuera de línea/protegido o eliminarlo cuando ya no se necesite; no publicarlo.
- [ ] No volver a reescribir historial compartido ni hacer force-push sin coordinar con el propietario/colaboradores.

**Resultado a registrar:** fecha de purga, estado de cada URL (código HTTP), forks/copias restantes y evidencia de la confirmación.

---

## B. Cuentas y contraseñas

### B1. Re-confirmar la BD local (solo lectura; no imprimir hashes)
Desde la raíz del repositorio, con el entorno que use la app:

```powershell
python -c "import sqlite3; c=sqlite3.connect('file:oraculum.db?mode=ro', uri=True); print('users:', c.execute(\"SELECT username FROM users WHERE lower(username) IN ('felipe','juan','pepe')\").fetchall()); print('readings:', c.execute(\"SELECT DISTINCT user_id FROM readings WHERE lower(user_id) IN ('felipe','juan','pepe')\").fetchall())"
```

- [ ] Resultado esperado: listas vacías `[]`. La comprobación previa de run-2 ya las dio vacías; registrar la fecha si se repite.
- Si `ORACULUM_DATABASE_URL` apunta a otra ruta local, usar esa base y la misma consulta; nunca seleccionar `hashed_password`.

### B2. Verificar cualquier BD remota/producción (solo lectura)
Con un usuario de solo lectura y sin imprimir columnas de hash:

```sql
-- Ejecutar en la BD real; el nombre de tabla es users/readings en este proyecto.
SELECT username FROM users WHERE lower(username) IN ('felipe','juan','pepe');
SELECT DISTINCT user_id FROM readings WHERE lower(user_id) IN ('felipe','juan','pepe');
```

- [ ] Confirmar si existen esas cuentas o lecturas asociadas en producción/remoto; si existen, deshabilitarlas/eliminarlas según política y rotar contraseñas.
- [ ] Revisar también backups/dumps/snapshots gestionados por el propietario si aplica.
- [ ] Registrar solo nombres de usuario/recuentos, nunca hashes ni contraseñas.

### B3. Contraseñas reutilizadas fuera de Oraculum
- [ ] Identificar en el gestor de contraseñas/otros servicios dónde se reutilizaron las contraseñas antiguas de `felipe`, `juan` y `pepe`.
- [ ] Cambiar esas contraseñas en cada servicio afectado y activar MFA donde sea posible.
- [ ] No probar contraseñas contra servicios externos para “comprobar” reutilización; la verificación es humana/documental.

### B4. Decisión sobre rotación de secretos de la app
- [ ] Postura de run-2: la rotación de `ORACULUM_SECRET_KEY`, `DEEPSEEK_API_KEY` y credenciales API/JWT **no es obligatoria** por lo encontrado en el repositorio (la clave local pasa la validación endurecida; `DEEPSEEK_API_KEY` nunca apareció en historial alcanzable; `.env` nunca fue rastreado; la BD local no tiene usuarios legados).
- [ ] Si hay sospecha de exposición en chats/logs/otros medios: rotar `ORACULUM_SECRET_KEY` (invalida tokens JWT existentes), `DEEPSEEK_API_KEY` y cualquier credencial API afectada en el entorno de despliegue, nunca en git.
- [ ] Registrar decisión y fecha.

---

## C. Revisión read-only del despliegue (sin tráfico de prueba)

Registrar para cada punto el valor efectivo y la fuente (manifiesto, `printenv` redactado, panel de ingress, logs). No pegar secretos.

### C0. Inventario base
- [ ] Comando/entrada real de arranque (Dockerfile/Cmd/override/Kubernetes/systemd).
- [ ] Número de workers/réplicas y topología de ingress/reverse-proxy/LB/NAT.
- [ ] Variables relevantes (sin secretos): `ENABLE_DOCS`, `FORWARDED_ALLOW_IPS`, `RATE_LIMIT_MAX_REQUESTS`, `RATE_LIMIT_WINDOW_SECONDS`, `ORACULUM_RATE_LIMIT_PATH`, `ORACULUM_ADMIN_USERS`, `ORACULUM_LLM_PROVIDER`, `OLLAMA_ENABLED`, `ORACULUM_CACHE_MAX_ENTRIES`, `MAX_REQUEST_BODY_BYTES`, `ORACULUM_BUDGET_PATH`/presupuesto, URLs de remote engines, `ORACULUM_DATABASE_URL` (host/tipo, sin credenciales).
- [ ] Revisar si el despliegue coincide con `Dockerfile` (`FORWARDED_ALLOW_IPS=""`, CMD sin `--workers`) y README (`--no-proxy-headers` local).

### C1. Rate limit por IP y topología (`client-ip-limit-scope`)
- [ ] ¿Hay reverse proxy/NAT compartido delante de Uvicorn? ¿`request.client.host` es el cliente final o la IP del proxy?
- [ ] ¿Uvicorn tiene `proxy_headers` activado / `FORWARDED_ALLOW_IPS` definido? ¿Coincide con el Dockerfile/README?
- [ ] ¿Cuántos workers/réplicas hay? ¿`ORACULUM_RATE_LIMIT_PATH` está configurado en volumen compartido?
- [ ] ¿El ingress aplica un límite por IP independiente a `POST /api/auth/login` y `/api/auth/register`?
- [ ] Registrar si el bucket pre-auth es compartido por proxy/NAT o multiplicado por workers.

### C2. Confianza en forwarded headers (`forwarded-header-rate-limit-trust`)
- [ ] Opciones efectivas de Uvicorn: `--no-proxy-headers`, `proxy_headers`, `FORWARDED_ALLOW_IPS`/`forwarded_allow_ips`, `--workers`.
- [ ] ¿El proxy sobrescribe, elimina, añade o pasa `X-Forwarded-For` del cliente?
- [ ] ¿Uvicorn es alcanzable directamente o solo a través de proxy confiable / loopback?
- [ ] Confirmar si el despliegue cumple la mitigación del Dockerfile (`FORWARDED_ALLOW_IPS=""`) o README (`--no-proxy-headers`).

### C3. Almacén compartido de rate limit y event loop (`shared-store-blocking-io`)
- [ ] ¿`ORACULUM_RATE_LIMIT_PATH` está configurado? ¿En volumen compartido o local? ¿Permisos/limpieza de `.lock`?
- [ ] Revisar logs existentes por `No se pudo adquirir el lock del rate limit`, `TimeoutError`, HTTP 500 o picos de latencia.
- [ ] Registrar topología de workers/event loop y latencia/fsync del volumen; no generar carga.

### C4. Auth routes y bearer subject (`auth-route-bearer-subject-quota-scope`)
- [ ] Confirmar límites de ingress/WAF por IP en register/login.
- [ ] Registrar worker/réplica, uso de `ORACULUM_RATE_LIMIT_PATH`, coste bcrypt/CPU y si existe alguna cuota de creación de cuentas o bloqueo de login fallido fuera de esta app.
- [ ] No enviar solicitudes de prueba con tokens propios.

### C5. `GET /health` (`...:/health:pre-auth-db-probe-shared-worker-pool`)
- [ ] Política de ingress/LB/WAF para `/health`: límites por IP/globales, timeouts, intervalos de sondas.
- [ ] Workers/réplicas, límites CPU/threads, backend de BD y overrides de pool, timeouts de sonda.
- [ ] Revisar logs/métricas existentes: latencia de sondas, 503/degraded, reinicios, peticiones autenticadas retrasadas.
- [ ] No lanzar ráfagas de `/health`.

### C6. `/docs`, `/redoc`, `/openapi.json` (`...:docs-openapi-unlimited-preauth-work`)
- [ ] Valor efectivo de `ENABLE_DOCS`. Si es `true`, evaluar desactivarlo en producción (`ENABLE_DOCS=false`) o proteger docs/OpenAPI en ingress.
- [ ] Comando/contenedor: `--workers`, `--limit-concurrency`, cuotas CPU/memoria/egress.
- [ ] Política de ingress/WAF/CDN: rate/concurrencia por cliente y caché de respuestas para `/docs`, `/redoc`, `/openapi.json`.
- [ ] Revisar logs/métricas existentes (tasas, códigos, bloqueos/caché) sin enviar peticiones.

### C7. Otros hechos de despliegue
- [ ] Leer `ORACULUM_ADMIN_USERS` efectivo y contrastar en solo lectura la tabla `users` (¿algún admin allowlisted ya existía antes de la reserva?).
- [ ] Revisar URLs de remote engines (`ORACULUM_REMOTE_*`), si usan HTTPS y si siguen redirects; tratar endpoints como infraestructura confiable.
- [ ] Revisar `OLLAMA_ENABLED`/`OLLAMA_BASE_URL` y coste configurado (`OLLAMA_COST_PER_1K`).
- [ ] Revisar `ALLOWED_HOSTS`/`ALLOWED_ORIGINS`, tamaño máximo de body, ruta/permisos de budget/logs, retención de logs y redacción de access logs.
- [ ] Revisar pool/backend SQLite/DB y si hay backups con datos legados.

---

## D. Planes locales que requieren sandbox aprobado (no ejecutar en este host)
Los pasos locales acotados de cada lead (fixtures de dos cuentas, cabeceras forwarded, concurrencia de `/health`, docs/OpenAPI, lock del rate limiter, proxy compartido) están detallados en `NEEDS-VALIDATION.md`. Solo ejecutarlos dentro de un sandbox con red deshabilitada, entorno allowlist vacío, target de solo lectura, escrituras solo en scratch, límites bajos de CPU/memoria/tiempo y promoción controlada por el padre. Hoy no están disponibles en este host.

---

## E. Qué devolver para analizar (sanitizado)
- Configuración efectiva/manifiestos sin secretos.
- Capturas o extractos de logs redactados (sin tokens, sin `Authorization`, sin hashes ni contraseñas).
- Resultados de las consultas SQL de solo lectura (solo nombres/recuentos).
- Confirmación/número de ticket de GitHub y códigos HTTP de las URLs tras la purga.

Con eso se puede actualizar el estado de cada lead `needs_validation` y decidir si hace falta una nueva validación/re-auditoría; ningún resultado parcial debe convertirse en “confirmado” sin evidencia observada.
