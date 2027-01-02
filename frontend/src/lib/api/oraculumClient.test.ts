import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { loginUser, registerUser } from "@/lib/api/auth";
import { getAccessToken, saveSession } from "@/lib/auth/session";

import {
  ApiError,
  apiRequest,
  parseRetryAfter,
  resetApiClientState,
  setUnauthorizedHandler,
} from "./oraculumClient";

function jsonResponse(
  status: number,
  body: unknown,
  headers: Record<string, string> = {},
): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json", ...headers },
  });
}

describe("oraculumClient", () => {
  let fetchMock: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "https://api.oraculum.test");
    sessionStorage.clear();
    localStorage.clear();
    resetApiClientState();
    fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
    sessionStorage.clear();
    localStorage.clear();
    resetApiClientState();
  });

  it("envía Authorization y X-Request-ID sin registrar secretos", async () => {
    const logSpy = vi.spyOn(console, "log").mockImplementation(() => undefined);
    const errorSpy = vi.spyOn(console, "error").mockImplementation(() => undefined);
    const warnSpy = vi.spyOn(console, "warn").mockImplementation(() => undefined);
    saveSession({ accessToken: "super-secret-jwt", expiresInSeconds: 3600 });
    fetchMock.mockResolvedValueOnce(jsonResponse(200, { username: "ada" }));

    const result = await apiRequest<{ username: string }>("/api/auth/me");

    expect(result.username).toBe("ada");
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("https://api.oraculum.test/api/auth/me");
    const headers = init.headers as Headers;
    expect(headers.get("Authorization")).toBe("Bearer super-secret-jwt");
    expect(headers.get("X-Request-ID")).toBeTruthy();
    expect(init.credentials).toBe("omit");
    expect(logSpy).not.toHaveBeenCalled();
    expect(errorSpy).not.toHaveBeenCalled();
    expect(warnSpy).not.toHaveBeenCalled();
  });

  it("login usa form-urlencoded, no envía Bearer y guarda la sesión", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse(200, {
        access_token: "new-jwt",
        token_type: "bearer",
        expires_in: 1800,
      }),
    );

    await loginUser({ username: "ada", password: "correct horse" });

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("https://api.oraculum.test/api/auth/login");
    const headers = init.headers as Headers;
    expect(headers.get("Authorization")).toBeNull();
    expect(headers.get("Content-Type")).toBe("application/x-www-form-urlencoded");
    expect(init.body).toBeInstanceOf(URLSearchParams);
    const body = init.body as URLSearchParams;
    expect(body.get("username")).toBe("ada");
    expect(body.get("password")).toBe("correct horse");
    expect(getAccessToken()).toBe("new-jwt");
  });

  it("registro envía JSON sin Bearer", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse(201, { message: "Usuario registrado correctamente" }),
    );

    await registerUser({ username: "ada", password: "correct horse" });

    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("https://api.oraculum.test/api/auth/register");
    const headers = init.headers as Headers;
    expect(headers.get("Authorization")).toBeNull();
    expect(headers.get("Content-Type")).toBe("application/json");
    expect(init.body).toBe(JSON.stringify({ username: "ada", password: "correct horse" }));
  });

  it("un 401 protegido dispara el cierre global una vez e incluye X-Request-ID", async () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    saveSession({ accessToken: "jwt", expiresInSeconds: 3600 });
    fetchMock.mockResolvedValueOnce(
      jsonResponse(401, { detail: "No autorizado" }, { "X-Request-ID": "srv-request-1" }),
    );

    const error = await apiRequest("/api/auth/me").catch((reason: unknown) => reason);

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 401, requestId: "srv-request-1" });
    expect(handler).toHaveBeenCalledTimes(1);
  });

  it("un 401 en login es error local y no cierra la sesión ni redirige", async () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    saveSession({ accessToken: "existing-jwt", expiresInSeconds: 3600 });
    fetchMock.mockResolvedValueOnce(jsonResponse(401, { detail: "Credenciales inválidas" }));

    const error = await loginUser({ username: "ada", password: "mala" }).catch(
      (reason: unknown) => reason,
    );

    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(401);
    expect(handler).not.toHaveBeenCalled();
    expect(getAccessToken()).toBe("existing-jwt");
  });

  it("un 403 no toca la sesión ni dispara el cierre global", async () => {
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    saveSession({ accessToken: "jwt", expiresInSeconds: 3600 });
    fetchMock.mockResolvedValueOnce(jsonResponse(403, { detail: "Acceso restringido" }));

    const error = await apiRequest("/api/internal/metrics").catch((reason: unknown) => reason);

    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(403);
    expect((error as ApiError).message).toBe("Acceso restringido");
    expect(handler).not.toHaveBeenCalled();
    expect(getAccessToken()).toBe("jwt");
  });

  it("parsea Retry-After en segundos y fecha HTTP", () => {
    expect(parseRetryAfter("12")).toBe(12);
    expect(parseRetryAfter("0")).toBe(0);
    expect(parseRetryAfter("basura", 0)).toBeNull();
    expect(parseRetryAfter(null)).toBeNull();

    const now = Date.parse("Wed, 21 Oct 2015 07:27:45 GMT");
    expect(parseRetryAfter("Wed, 21 Oct 2015 07:28:00 GMT", now)).toBe(15);
    expect(parseRetryAfter("Wed, 21 Oct 2015 07:27:00 GMT", now)).toBe(0);
  });

  it("429 respeta Retry-After y usa espera progresiva si falta", async () => {
    fetchMock
      .mockResolvedValueOnce(
        jsonResponse(429, { detail: "Límite" }, { "Retry-After": "7" }),
      )
      .mockResolvedValueOnce(jsonResponse(429, { detail: "Límite" }))
      .mockResolvedValueOnce(jsonResponse(429, { detail: "Límite" }));

    const withHeader = (await apiRequest("/api/v1/tarot/analysis", {
      method: "POST",
      body: { query: "hola" },
    }).catch((reason: unknown) => reason)) as ApiError;
    expect(withHeader.status).toBe(429);
    expect(withHeader.retryAfterSeconds).toBe(7);
    expect(withHeader.message).toContain("7 s");

    const firstFallback = (await apiRequest("/api/v1/tarot/analysis", {
      method: "POST",
      body: { query: "hola" },
    }).catch((reason: unknown) => reason)) as ApiError;
    expect(firstFallback.retryAfterSeconds).toBe(1);

    const secondFallback = (await apiRequest("/api/v1/tarot/analysis", {
      method: "POST",
      body: { query: "hola" },
    }).catch((reason: unknown) => reason)) as ApiError;
    expect(secondFallback.retryAfterSeconds).toBe(2);
  });

  it("413 muestra un mensaje explícito y no trunca el cuerpo enviado", async () => {
    const payload = { query: "a".repeat(200_000) };
    fetchMock.mockResolvedValueOnce(jsonResponse(413, { detail: "Payload Too Large" }));

    const error = (await apiRequest("/api/v1/tarot/analysis", {
      method: "POST",
      body: payload,
    }).catch((reason: unknown) => reason)) as ApiError;

    expect(error).toBeInstanceOf(ApiError);
    expect(error.status).toBe(413);
    expect(error.message).toContain("demasiado grande");
    expect(error.message).not.toContain("Payload Too Large");
    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(init.body).toBe(JSON.stringify(payload));
  });

  it("incluye el X-Request-ID generado cuando la respuesta no lo devuelve", async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(500, {}));

    const error = (await apiRequest("/api/v1/tarot/analysis").catch(
      (reason: unknown) => reason,
    )) as ApiError;
    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    const sentRequestId = (init.headers as Headers).get("X-Request-ID");

    expect(sentRequestId).toBeTruthy();
    expect(error.requestId).toBe(sentRequestId);
  });

  it("convierte fallos de red en ApiError controlado", async () => {
    fetchMock.mockRejectedValueOnce(new TypeError("Failed to fetch"));

    const error = (await apiRequest("/health").catch((reason: unknown) => reason)) as ApiError;

    expect(error).toBeInstanceOf(ApiError);
    expect(error.kind).toBe("network");
    expect(error.message).toContain("No se pudo conectar");
  });
});
