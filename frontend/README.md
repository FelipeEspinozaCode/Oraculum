# Oraculum · Frontend

Frontend desacoplado de Oraculum. Se publica como **sitio estático en Netlify** y consume la API de FastAPI, que es la única autoridad para autenticación, lecturas, créditos, checkout y webhooks.

## Decisiones fijadas

- **Next.js 16 App Router + TypeScript + Tailwind CSS 4**, con `output: "export"` en `out/`.
- **Sin SSR, Route Handlers, Server Actions, ISR ni Functions de Next.js.** Netlify publica únicamente el artefacto estático `out/`; las cabeceras viven en `netlify.toml` y `NETLIFY_NEXT_PLUGIN_SKIP=true` evita el adaptador SSR. Aunque una versión reciente de Netlify detecte el framework y ejecute su adaptador, el build debe publicar cero Functions.
- **Directorio `frontend/` dentro del repositorio**, con dependencias y lockfile propios. La rama de trabajo es `feat/frontend-oraculum`.
- **FastAPI es el backend**. El navegador nunca calcula precios, créditos ni resultados de una lectura.
- **Pagos fail-closed**: hasta elegir pasarela, el frontend solo podrá mostrar el estado “pagos no disponibles” que devuelva la API. No hay claves ni SDK de pago en este paquete.
- **Runas y carta astral no se simulan.** Sus rutas existen como base visual, pero las lecturas reales esperan motor de runas y datos astronómicos en FastAPI.

## Estado de esta base

Incluido:

- scaffold estático, rutas base, `404`, estilos y tokens visuales;
- escenario CSS inicial (`WizardBackdrop`), sin imagen ni Canvas todavía;
- providers globales de TanStack Query y `MotionConfig reducedMotion="user"`;
- registro de modos, tarjeta interactiva con animación de reposo/hover/pulsación y página de modo;
- validación y normalización de `NEXT_PUBLIC_API_BASE_URL`;
- `session.ts` como único módulo que usa `sessionStorage`, con caducidad y suscripción;
- `oraculumClient` con `Authorization`, `X-Request-ID`, errores controlados (`413`, `429` con `Retry-After` en segundos/fecha HTTP o espera progresiva), sin logs de secretos;
- manejo global de `401` fuera de `/login` y `/registro`: cancela queries, vacía la caché privada de TanStack Query y redirige una sola vez; `403` no cierra sesión;
- vistas `/login`, `/registro` y `/cuenta` con TanStack Query conectadas a la API real;
- tests, lint, typecheck, build y job de CI.

Pendiente en siguientes entregas:

- catálogo, `CheckoutModal`, `/checkout` y `/pago/resultado` (pagos siguen fail-closed);
- imagen/vídeo del hechicero, Canvas 2D de brasas y escenas completas de tarot, runas y carta astral;
- integración de lecturas reales y datos de carta natal.

## Estructura

```text
frontend/
├── src/
│   ├── app/                         # Rutas estáticas (App Router)
│   │   ├── layout.tsx               # Providers, escenario, cabecera y pie
│   │   ├── page.tsx                 # Inicio
│   │   ├── not-found.tsx
│   │   └── lecturas/[modo]/page.tsx # tarot | runas | carta-astral
│   ├── components/
│   │   ├── layout/                  # Cabecera y pie
│   │   └── scene/WizardBackdrop.tsx
│   ├── features/
│   │   ├── auth/                    # LoginForm, RegisterForm y AccountView
│   │   └── readings/                # Registro de modos, tarjeta, sigilo y escena base
│   ├── lib/
│   │   ├── api/                     # oraculumClient y llamadas de auth/saldo
│   │   ├── auth/                    # session.ts, useSession y handler de 401
│   │   ├── config/env.ts            # Validación de NEXT_PUBLIC_API_BASE_URL
│   │   ├── motion/                  # Duraciones, curvas y variantes compartidas
│   │   └── query/client.ts          # Configuración y limpieza de TanStack Query
│   └── providers/AppProviders.tsx
├── netlify.toml
├── next.config.ts
├── vitest.config.mts
└── package.json
```

Las funcionalidades futuras se organizan por dominio en `src/features/<dominio>/` y no dentro de `app/`, para que las rutas solo compongan pantallas. La API y su cliente vivirán en `src/lib/api/`; la sesión, en `src/lib/auth/`.

## Rutas

| Ruta | Estado |
|---|---|
| `/` | Inicio y elección de modo. |
| `/lecturas/tarot/` | Ruta habilitada; módulo en preparación, sin lectura simulada. |
| `/lecturas/runas/` | Próximamente; requiere motor real en FastAPI. |
| `/lecturas/carta-astral/` | Próximamente; requiere posiciones astronómicas reales. |
| `/login/` | Acceso con `application/x-www-form-urlencoded`; el `401` es error local de formulario. |
| `/registro/` | Alta de usuario y login posterior; errores de conflicto/validación explícitos. |
| `/cuenta/` | Identidad y saldo reales vía TanStack Query; cierre de sesión con limpieza de caché. |
| `/checkout/`, `/pago/resultado/` | Planificadas; los pagos siguen fail-closed hasta configurar pasarela. |

Las rutas dinámicas se generan en build con `generateStaticParams` y `dynamicParams = false`. Un modo desconocido termina en el `404` estático.

## Movimiento y rendimiento

- `MotionConfig reducedMotion="user"` está activo en toda la app. Las animaciones CSS se desactivan con `@media (prefers-reduced-motion: reduce)`.
- Las animaciones decorativas deben usar `transform` y `opacity`. Los `filter`/`box-shadow` grandes se reservan para estados concretos.
- Cualquier Canvas futuro debe usar 2D, limitar DPR y partículas, pausarse con `document.visibilityState` e `IntersectionObserver`, limpiar listeners y no iniciarse con movimiento reducido.
- El vídeo de fondo será opcional, silencioso y no se cargará con `save-data` o movimiento reducido.
- Las escenas pesadas se importarán dinámicamente por ruta.

## Comandos

Requisitos: Node 24 (`.nvmrc`) y npm.

```bash
cd frontend
npm ci
npm run dev        # desarrollo en http://localhost:3000
npm run lint
npm run typecheck  # next typegen + tsc --noEmit
npm run test
npm run build      # genera out/
npm run check      # lint + typecheck + test + build
```

No hay `npm start`: el artefacto es estático. Para una comprobación local del build puede servirse `out/` con cualquier servidor estático que resuelva directorios con `index.html`.

## Variables de entorno

| Variable | Ámbito | Notas |
|---|---|---|
| `NEXT_PUBLIC_API_BASE_URL` | Pública, se incrusta en build | Única variable del frontend. En producción debe ser HTTPS; en local puede ser `http://127.0.0.1:8000`. |

- Copiar `.env.example` a `.env.local` solo si hace falta; `.env.local` está ignorado.
- No incluir secretos, tokens ni claves de pasarela en variables `NEXT_PUBLIC_*`.
- En desarrollo, si la variable falta se usa `http://127.0.0.1:8000`. En producción, la ausencia o una URL inválida produce un error explícito al resolver la configuración.

## Netlify

`netlify.toml` fija `base = "frontend"`, `command = "npm run build"` y `publish = "out"`, con Node 24 y `NETLIFY_NEXT_PLUGIN_SKIP=true`. Las cabeceras de seguridad básicas y la caché inmutable de `/_next/static/*` se aplican desde ese archivo. En el primer deploy hay que revisar los logs y confirmar que no se publicó ninguna Function ni runtime SSR; si el adaptador moderno de Netlify se ejecuta igualmente, debe limitarse a copiar el export estático.

Antes de desplegar o activar cobros, revisar la [puerta de frontend y pagos](../docs/security/FRONTEND-PAYMENTS-GATE.md) y la [checklist del propietario](../docs/security/OWNER-VERIFICATION-CHECKLIST.md). La verificación del entorno desplegado es de solo lectura; no se envían pruebas activas a producción.

## Límites de seguridad del cliente

- El JWT vive en `sessionStorage` y solo `src/lib/auth/session.ts` lee o escribe ese almacenamiento.
- Ante `401` en una petición protegida se limpia el token, se cancelan las queries en vuelo, se vacía la caché privada de TanStack Query y se redirige una sola vez a `/login?sesion=expirada`. Las rutas/endpoints de login y registro no disparan ese cierre global; un `403` nunca toca la sesión.
- Nunca se registran tokens, cabeceras `Authorization`, cuerpos de lectura ni respuestas completas de error.
- `oraculumClient` envía y expone `X-Request-ID`, respeta `Retry-After` en `429` (segundos o fecha HTTP) con espera progresiva si falta, muestra `413` con claridad sin truncar el cuerpo y no reintenta mutaciones automáticamente. Las queries no reintentan errores `4xx`.
- Las respuestas de la API se tratan como datos; el contenido narrativo se renderiza como texto, nunca como HTML.
