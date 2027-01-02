import { getAccessToken } from "@/lib/auth/session";
import { getApiBaseUrl } from "@/lib/config/env";

export type ApiErrorKind = "http" | "network" | "parse" | "aborted";

export type ApiErrorInit = {
  status?: number;
  requestId?: string;
  retryAfterSeconds?: number;
  kind?: ApiErrorKind;
};

export class ApiError extends Error {
  readonly status?: number;
  readonly requestId?: string;
  readonly retryAfterSeconds?: number;
  readonly kind: ApiErrorKind;

  constructor(message: string, init: ApiErrorInit = {}) {
    super(message);
    this.name = "ApiError";
    this.status = init.status;
    this.requestId = init.requestId;
    this.retryAfterSeconds = init.retryAfterSeconds;
    this.kind = init.kind ?? "http";
  }
}

export function isApiError(error: unknown): error is ApiError {
  return error instanceof ApiError;
}

export function getApiErrorMessage(error: unknown): string {
  if (isApiError(error)) {
    return error.message;
  }
  return "Ha ocurrido un error inesperado. Inténtalo de nuevo.";
}

export type QueryValue = string | number | boolean | null | undefined;

export type ApiRequestOptions = {
  method?: string;
  /** Objeto JSON, `URLSearchParams` o cuerpo ya serializado. Nunca se trunca. */
  body?: BodyInit | Record<string, unknown>;
  headers?: Record<string, string>;
  /** Adjunta `Authorization: Bearer` si hay sesión. Por defecto `true`. */
  auth?: boolean;
  /** Desactiva el logout global ante 401 (solo para flujos de auth locales). */
  skipUnauthorizedHandling?: boolean;
  signal?: AbortSignal;
  query?: Record<string, QueryValue>;
};

type UnauthorizedHandler = () => void | Promise<void>;

const AUTH_ENDPOINT_PREFIXES = ["/api/auth/login", "/api/auth/register"];
const RATE_LIMIT_FALLBACK_BASE_SECONDS = 1;
const RATE_LIMIT_FALLBACK_MAX_SECONDS = 60;

let unauthorizedHandler: UnauthorizedHandler | null = null;
const consecutiveRateLimits = new Map<string, number>();

export function setUnauthorizedHandler(handler: UnauthorizedHandler | null): void {
  unauthorizedHandler = handler;
}

export function removeUnauthorizedHandler(handler: UnauthorizedHandler): void {
  if (unauthorizedHandler === handler) {
    unauthorizedHandler = null;
  }
}

/** Reinicia el estado en memoria del cliente entre pruebas. */
export function resetApiClientState(): void {
  unauthorizedHandler = null;
  consecutiveRateLimits.clear();
}

function isAuthEndpoint(path: string): boolean {
  const pathname = path.split("?")[0];
  return AUTH_ENDPOINT_PREFIXES.some((prefix) => pathname === prefix);
}

function createRequestId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `req-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

function buildUrl(path: string, query?: Record<string, QueryValue>): string {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = new URL(`${getApiBaseUrl()}${normalizedPath}`);

  if (query) {
    for (const [key, value] of Object.entries(query)) {
      if (value === null || value === undefined) {
        continue;
      }
      url.searchParams.set(key, String(value));
    }
  }

  return url.toString();
}

function isJsonBody(body: ApiRequestOptions["body"]): body is Record<string, unknown> {
  if (!body || typeof body !== "object") {
    return false;
  }
  if (
    body instanceof FormData ||
    body instanceof URLSearchParams ||
    body instanceof Blob ||
    body instanceof ArrayBuffer ||
    ArrayBuffer.isView(body) ||
    body instanceof ReadableStream
  ) {
    return false;
  }
  return true;
}

function prepareBody(
  body: ApiRequestOptions["body"],
  headers: Headers,
): BodyInit | undefined {
  if (body === undefined) {
    return undefined;
  }

  if (isJsonBody(body)) {
    if (!headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
    return JSON.stringify(body);
  }

  if (body instanceof URLSearchParams && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/x-www-form-urlencoded");
  }

  return body;
}

/** Parsea `Retry-After` en segundos o fecha HTTP. Devuelve `null` si falta o es inválido. */
export function parseRetryAfter(header: string | null, nowMs = Date.now()): number | null {
  if (!header) {
    return null;
  }

  const value = header.trim();
  if (!value) {
    return null;
  }

  if (/^\d+$/.test(value)) {
    const seconds = Number(value);
    if (!Number.isFinite(seconds)) {
      return null;
    }
    return Math.max(0, Math.ceil(seconds));
  }

  const timestamp = Date.parse(value);
  if (Number.isNaN(timestamp)) {
    return null;
  }
  return Math.max(0, Math.ceil((timestamp - nowMs) / 1000));
}

function nextFallbackRetryAfter(attemptKey: string): number {
  const previous = consecutiveRateLimits.get(attemptKey) ?? 0;
  consecutiveRateLimits.set(attemptKey, previous + 1);
  return Math.min(
    RATE_LIMIT_FALLBACK_MAX_SECONDS,
    RATE_LIMIT_FALLBACK_BASE_SECONDS * 2 ** previous,
  );
}

async function extractDetail(response: Response): Promise<string | undefined> {
  const contentType = response.headers.get("content-type") ?? "";
  if (!contentType.toLowerCase().includes("application/json")) {
    return undefined;
  }

  try {
    const payload: unknown = await response.json();
    if (!payload || typeof payload !== "object" || !("detail" in payload)) {
      return undefined;
    }
    const detail = (payload as { detail?: unknown }).detail;
    if (typeof detail === "string") {
      const trimmed = detail.trim();
      return trimmed.length > 0 && trimmed.length <= 300 ? trimmed : undefined;
    }
  } catch {
    return undefined;
  }

  return undefined;
}

function defaultMessageForStatus(status: number): string {
  if (status === 401) {
    return "La sesión ha caducado. Vuelve a iniciar sesión.";
  }
  if (status === 403) {
    return "No tienes permiso para realizar esta acción.";
  }
  if (status === 404) {
    return "No se encontró el recurso solicitado.";
  }
  if (status === 409) {
    return "La operación entra en conflicto con el estado actual.";
  }
  if (status === 422) {
    return "Los datos enviados no son válidos.";
  }
  if (status >= 500) {
    return "El servidor no está disponible. Inténtalo de nuevo más tarde.";
  }
  return "No se pudo completar la solicitud.";
}

async function buildHttpError(
  response: Response,
  requestId: string,
  attemptKey: string,
): Promise<ApiError> {
  const status = response.status;
  const responseRequestId = response.headers.get("X-Request-ID") || requestId;
  const detail = await extractDetail(response);

  if (status === 413) {
    return new ApiError(
      "El contenido es demasiado grande para enviarlo. Reduce el tamaño e inténtalo de nuevo.",
      { status, requestId: responseRequestId, kind: "http" },
    );
  }

  if (status === 429) {
    const parsed = parseRetryAfter(response.headers.get("Retry-After"));
    const retryAfterSeconds = parsed ?? nextFallbackRetryAfter(attemptKey);
    return new ApiError(
      `Demasiadas solicitudes. Espera ${retryAfterSeconds} s antes de volver a intentarlo.`,
      {
        status,
        requestId: responseRequestId,
        retryAfterSeconds,
        kind: "http",
      },
    );
  }

  if (status === 422) {
    return new ApiError(defaultMessageForStatus(status), {
      status,
      requestId: responseRequestId,
      kind: "http",
    });
  }

  return new ApiError(detail ?? defaultMessageForStatus(status), {
    status,
    requestId: responseRequestId,
    kind: "http",
  });
}

async function readSuccessBody<T>(response: Response, requestId: string): Promise<T> {
  if (response.status === 204) {
    return undefined as T;
  }

  const text = await response.text();
  if (!text) {
    return undefined as T;
  }

  const contentType = response.headers.get("content-type") ?? "";
  if (contentType.toLowerCase().includes("application/json")) {
    try {
      return JSON.parse(text) as T;
    } catch {
      throw new ApiError("La respuesta del servidor no es válida.", {
        status: response.status,
        requestId,
        kind: "parse",
      });
    }
  }

  return text as T;
}

/**
 * Cliente HTTP único de Oraculum.
 *
 * - Envía `Authorization: Bearer` (si hay sesión) y `X-Request-ID`.
 * - Nunca registra tokens, cabeceras `Authorization`, cuerpos de lectura ni
 *   respuestas completas de error.
 * - Ante 401 fuera de los endpoints de login/registro dispara el cierre global.
 * - Ante 403 no toca la sesión.
 * - No reintenta automáticamente; las mutaciones las controla TanStack Query.
 */
export async function apiRequest<T>(
  path: string,
  options: ApiRequestOptions = {},
): Promise<T> {
  const method = (options.method ?? "GET").toUpperCase();
  const requestId = createRequestId();
  const headers = new Headers(options.headers);
  headers.set("Accept", "application/json");
  headers.set("X-Request-ID", requestId);

  const authEndpoint = isAuthEndpoint(path);
  if (options.auth !== false && !authEndpoint) {
    const token = getAccessToken();
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }
  }

  const body = prepareBody(options.body, headers);
  const url = buildUrl(path, options.query);
  const attemptKey = `${method} ${path.split("?")[0]}`;

  let response: Response;
  try {
    response = await fetch(url, {
      method,
      headers,
      body,
      signal: options.signal,
      credentials: "omit",
      cache: "no-store",
    });
  } catch (error) {
    if (options.signal?.aborted) {
      throw new ApiError("La solicitud se canceló.", { kind: "aborted" });
    }
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiError("La solicitud se canceló.", { kind: "aborted" });
    }
    throw new ApiError(
      "No se pudo conectar con el servidor. Comprueba tu conexión e inténtalo de nuevo.",
      { kind: "network" },
    );
  }

  const responseRequestId = response.headers.get("X-Request-ID") || requestId;

  if (!response.ok) {
    const apiError = await buildHttpError(response, requestId, attemptKey);

    if (response.status !== 429) {
      consecutiveRateLimits.delete(attemptKey);
    }

    if (
      response.status === 401 &&
      !authEndpoint &&
      options.skipUnauthorizedHandling !== true &&
      unauthorizedHandler
    ) {
      void unauthorizedHandler();
    }

    throw apiError;
  }

  consecutiveRateLimits.delete(attemptKey);
  return readSuccessBody<T>(response, responseRequestId);
}
