import type { QueryClient } from "@tanstack/react-query";

import { clearPrivateQueryCache } from "@/lib/query/client";

import { clearSession } from "./session";

export type UnauthorizedHandler = () => void | Promise<void>;

const AUTH_PATHS = new Set(["/login", "/registro"]);

export function isAuthPath(pathname: string): boolean {
  const normalized = pathname.replace(/\/+$/, "") || "/";
  return AUTH_PATHS.has(normalized);
}

export type UnauthorizedHandlerOptions = {
  navigate?: (url: string) => void;
  getPathname?: () => string;
};

/**
 * Cierra la sesión local, cancela queries y vacía la caché privada ante un 401.
 *
 * - En `/login` y `/registro` limpia estado pero no redirige (evita bucles).
 * - Redirige como máximo una vez por carga de documento.
 * - Un 403 nunca pasa por aquí.
 */
export function createUnauthorizedHandler(
  queryClient: QueryClient,
  options: UnauthorizedHandlerOptions = {},
): UnauthorizedHandler {
  const navigate =
    options.navigate ??
    ((url: string) => {
      window.location.replace(url);
    });
  const getPathname = options.getPathname ?? (() => window.location.pathname);
  let redirecting = false;

  return () => {
    clearSession();
    const cleanup = clearPrivateQueryCache(queryClient);

    if (redirecting || isAuthPath(getPathname())) {
      return cleanup;
    }

    redirecting = true;
    navigate("/login?sesion=expirada");
    return cleanup;
  };
}
