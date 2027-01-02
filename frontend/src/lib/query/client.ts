import { QueryClient } from "@tanstack/react-query";

function isClientError(error: unknown): boolean {
  if (!error || typeof error !== "object" || !("status" in error)) {
    return false;
  }
  const status = (error as { status?: unknown }).status;
  return typeof status === "number" && status >= 400 && status < 500;
}

/**
 * Configuración única de estado remoto.
 *
 * Las mutaciones (login, checkout, lectura) nunca se reintentan solas.
 * Las queries solo reintentan una vez fallos de red o 5xx; un 4xx (incluidos
 * 401, 403, 413 y 429) se muestra de inmediato.
 * La sesión limpiará esta caché al cerrar sesión o recibir un 401.
 */
export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        gcTime: 5 * 60_000,
        retry: (failureCount, error) => {
          if (isClientError(error)) {
            return false;
          }
          return failureCount < 1;
        },
        refetchOnWindowFocus: false,
      },
      mutations: {
        retry: 0,
      },
    },
  });
}

/**
 * Cancela peticiones en vuelo y vacía la caché privada antes de cerrar sesión
 * o atender un 401. Las claves privadas usan el prefijo `["private", ...]`;
 * hoy toda la caché de la app es privada, así que `clear()` evita fugas entre
 * cuentas.
 */
export async function clearPrivateQueryCache(queryClient: QueryClient): Promise<void> {
  await queryClient.cancelQueries();
  queryClient.clear();
}
