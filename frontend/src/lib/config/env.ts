const DEVELOPMENT_API_BASE_URL = "http://127.0.0.1:8000";

const LOCAL_HOSTNAMES = new Set(["localhost", "127.0.0.1", "[::1]"]);

/**
 * Devuelve la URL base pública de FastAPI, sin barra final.
 *
 * `NEXT_PUBLIC_API_BASE_URL` se incrusta en el bundle durante el build, por lo
 * que debe configurarse por contexto en Netlify. No es un lugar para secretos.
 */
export function getApiBaseUrl(): string {
  const raw = process.env.NEXT_PUBLIC_API_BASE_URL?.trim();

  if (!raw) {
    if (process.env.NODE_ENV === "development") {
      return DEVELOPMENT_API_BASE_URL;
    }

    throw new Error("NEXT_PUBLIC_API_BASE_URL no está configurada.");
  }

  let parsed: URL;
  try {
    parsed = new URL(raw);
  } catch {
    throw new Error("NEXT_PUBLIC_API_BASE_URL no es una URL válida.");
  }

  if (parsed.protocol !== "https:" && parsed.protocol !== "http:") {
    throw new Error("NEXT_PUBLIC_API_BASE_URL debe usar http o https.");
  }

  if (parsed.username || parsed.password) {
    throw new Error("NEXT_PUBLIC_API_BASE_URL no debe incluir credenciales.");
  }

  const isLocal = LOCAL_HOSTNAMES.has(parsed.hostname);
  if (process.env.NODE_ENV === "production" && parsed.protocol !== "https:" && !isLocal) {
    throw new Error("NEXT_PUBLIC_API_BASE_URL debe usar HTTPS fuera de localhost.");
  }

  return `${parsed.origin}${parsed.pathname}`.replace(/\/+$/, "");
}
