import { afterEach, describe, expect, it, vi } from "vitest";

import { getApiBaseUrl } from "./env";

describe("getApiBaseUrl", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it("usa un fallback local solo en desarrollo", () => {
    vi.stubEnv("NODE_ENV", "development");
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "");

    expect(getApiBaseUrl()).toBe("http://127.0.0.1:8000");
  });

  it("falla en producción si la variable no está configurada", () => {
    vi.stubEnv("NODE_ENV", "production");
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "");

    expect(() => getApiBaseUrl()).toThrow("NEXT_PUBLIC_API_BASE_URL no está configurada");
  });

  it("normaliza la URL y elimina barra final", () => {
    vi.stubEnv("NODE_ENV", "production");
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "https://api.oraculum.example/");

    expect(getApiBaseUrl()).toBe("https://api.oraculum.example");
  });

  it("conserva la ruta base sin query ni barra final", () => {
    vi.stubEnv("NODE_ENV", "production");
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "https://api.oraculum.example/v1/?debug=1#hash");

    expect(getApiBaseUrl()).toBe("https://api.oraculum.example/v1");
  });

  it("rechaza HTTP remoto en producción y acepta localhost", () => {
    vi.stubEnv("NODE_ENV", "production");
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "http://api.oraculum.example");

    expect(() => getApiBaseUrl()).toThrow("HTTPS");

    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "http://127.0.0.1:8000");
    expect(getApiBaseUrl()).toBe("http://127.0.0.1:8000");
  });

  it("rechaza credenciales embebidas en la URL pública", () => {
    vi.stubEnv("NODE_ENV", "production");
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "https://user:secret@api.oraculum.example");

    expect(() => getApiBaseUrl()).toThrow("credenciales");
  });

  it("rechaza valores que no son URLs", () => {
    vi.stubEnv("NODE_ENV", "development");
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "no-es-una-url");

    expect(() => getApiBaseUrl()).toThrow("URL válida");
  });
});
