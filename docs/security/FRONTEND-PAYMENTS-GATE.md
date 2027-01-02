# Puerta de despliegue — frontend, créditos y pagos

Esta puerta es **obligatoria** antes de habilitar cobros reales y debe revisarse de nuevo antes de cada despliegue de producción que cambie frontend, CORS, rate limit o facturación. Complementa [`OWNER-VERIFICATION-CHECKLIST.md`](./OWNER-VERIFICATION-CHECKLIST.md); no repite sus puntos de purga de GitHub, cuentas ni topología, que siguen vigentes.

Reglas de la revisión:

- Solo lectura sobre producción. No enviar tráfico de prueba, ráfagas ni webhooks falsos a endpoints desplegados.
- Las pruebas activas se ejecutan en local, CI, un sandbox del proveedor o un entorno aislado aprobado.
- Registrar valores efectivos y su fuente (configuración de Netlify, manifiesto, panel, logs redactados). Nunca pegar secretos.
- Una casilla solo se marca con fecha, evidencia y responsable.

## A. Sitio estático en Netlify

- [ ] El sitio usa `base = frontend`, `npm run build` y publica `out/`; no hay Functions ni SSR desplegados. Si el adaptador de Next.js de Netlify se ejecuta, solo copia el export estático.
- [ ] El build de producción termina con `output: "export"` y sin errores de tipo, lint ni tests. Se revisó que `cacheComponents` y `partialPrefetching` sigan desactivados (incompatibles con el export).
- [ ] Node está fijado (`.nvmrc` / `NODE_VERSION`) y el lockfile está versionado.
- [ ] La única variable pública del sitio es `NEXT_PUBLIC_API_BASE_URL`, con valor HTTPS de producción. No hay otras variables `NEXT_PUBLIC_*` con datos sensibles.
- [ ] Ningún archivo `.env`, `.env.local`, credencial, token ni log forma parte del repositorio, del artefacto publicado o de los logs de build.
- [ ] Las cabeceras de `netlify.toml` están presentes en producción: `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy` y caché inmutable para `/_next/static/*`.
- [ ] Las cabeceras no interfieren con el pago alojado: `X-Frame-Options` y `Referrer-Policy` no bloquean la navegación de nivel superior a `checkout_url` ni el retorno a `/pago/resultado`; `Permissions-Policy: payment=()` solo afecta a Payment Request API en este origen. Si se añade CSP, `connect-src` incluye el origen de la API y no se restringe la navegación ni el `form-action` hacia el dominio de la pasarela.
- [ ] La política CSP se revisó para los scripts inline del export estático. Si queda pendiente, está documentada como riesgo aceptado con responsable y fecha.
- [ ] Las rutas estáticas directas (`/`, `/lecturas/tarot/`, `/lecturas/runas/`, `/lecturas/carta-astral/`) responden correctamente y una ruta inexistente devuelve el `404`.
- [ ] Los dominios de deploy preview no llaman a la API de producción salvo que estén autorizados explícitamente y el riesgo esté aceptado.

## B. API, CORS y rate limit

- [ ] La API de producción usa HTTPS, `ALLOWED_HOSTS` incluye solo sus hosts reales y `ENABLE_DOCS` está desactivado o protegido en el ingress.
- [ ] `ALLOWED_ORIGINS` contiene únicamente el origen exacto de Netlify y el dominio personalizado si existe. No hay `*` ni comodines de subdominios de preview.
- [ ] `allow_credentials` sigue en `false`; la autenticación usa Bearer. No se añadieron cookies sin revisar CSRF.
- [ ] Se registró el número de workers/réplicas y la topología de proxy (checklist original, secciones C1–C3).
- [ ] Con más de un worker o réplica, el rate limit usa un almacén compartido y se comprobó que el mecanismo no bloquea el event loop bajo su carga esperada.
- [ ] `FORWARDED_ALLOW_IPS` / `--no-proxy-headers` coincide con la topología real; la API no es alcanzable directamente saltándose el proxy confiable.
- [ ] El límite de tamaño de cuerpo sigue activo (`413`) y el rate limit sigue devolviendo `429` con `Retry-After`.
- [ ] La ruta de webhook solo está exenta del límite general si se documentó y mantiene límite de cuerpo, verificación de firma y protección propia frente a abuso.

## C. Persistencia y créditos (bloqueante para cobrar)

- [ ] `ORACULUM_DATABASE_URL` apunta a una base persistente. Se registró motor, host y tipo de volumen sin credenciales.
- [ ] Si se usa SQLite, hay una sola instancia, volumen persistente, backups verificados y aceptación explícita de que no sirve para escalado horizontal. El estándar recomendado para cobrar es PostgreSQL.
- [ ] Las migraciones de créditos y pagos están aplicadas en producción (`alembic current` coincide con `head`).
- [ ] La app arranca correctamente contra la base vacía aplicando migraciones y no depende de `create_all` para tablas críticas de cobro.
- [ ] Un reinicio o reemplazo de instancia conserva usuarios, saldos, pagos y ledger.
- [ ] Se probó una restauración de backup en un entorno aislado y se registró el resultado.
- [ ] Existen restricciones únicas en base de datos para: clave de idempotencia de checkout, identificador de sesión del proveedor, identificador de evento de webhook y clave de idempotencia del ledger.
- [ ] Las transiciones de pago y los movimientos de créditos son atómicos; una lectura fallida libera su reserva y un reintento no descuenta dos veces.
- [ ] La única forma de acreditar créditos es un webhook verificado o una herramienta administrativa auditada. El frontend no envía importes ni cantidad de créditos.
- [ ] El catálogo de precios está definido en el backend y el frontend solo lo muestra.

## D. Pasarela (cuando exista proveedor elegido)

- [ ] Mientras no haya proveedor configurado, producción falla cerrado: checkout responde `503`, webhook desconocido `404` y no se acredita ningún crédito.
- [ ] El adaptador del proveedor está aislado en `services/billing`; las rutas no importan SDK ni conocen firmas específicas.
- [ ] La verificación de firma se hace sobre el cuerpo original, con comparación en tiempo constante, tolerancia temporal cuando el proveedor lo permita y rechazo registrado sin filtrar secretos.
- [ ] Un evento con importe, moneda, cuenta o pago que no coincide con el registro local se rechaza sin acreditar.
- [ ] Un evento duplicado o fuera de orden responde correctamente y no duplica créditos.
- [ ] Se probaron en sandbox: pago correcto, pago abandonado, firma inválida, reintento del proveedor y caída temporal de la API.
- [ ] La página `/pago/resultado` no acredita por query string; solo consulta el estado y refresca el saldo.
- [ ] Se documentaron endpoint de webhook, rotación de secretos, conciliación manual y procedimiento de reembolso/incidencia.
- [ ] Los logs de pago no contienen firmas, tokens, datos de tarjeta ni datos personales innecesarios.

## E. Evidencia y aprobación

Registrar sin secretos:

| Punto | Valor observado / referencia | Fuente | Fecha | Responsable |
|---|---|---|---|---|
| Build y publicación Netlify | | | | |
| CORS / hosts | | | | |
| Workers, proxy y rate limit | | | | |
| Base de datos y migraciones | | | | |
| Restauración de backup | | | | |
| Proveedor y sandbox | | | | |

- [ ] Revisión completada y aprobada por el propietario antes de activar `PAYMENTS_PROVIDER` en producción.
