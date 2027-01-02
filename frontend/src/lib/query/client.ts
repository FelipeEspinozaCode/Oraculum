import { QueryClient } from "@tanstack/react-query";

/**
 * Configuración única de estado remoto.
 *
 * Las mutaciones (login, checkout, lectura) nunca se reintentan solas.
 * La sesión limpiará esta caché al cerrar sesión o recibir un 401.
 */
export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        gcTime: 5 * 60_000,
        retry: 1,
        refetchOnWindowFocus: false,
      },
      mutations: {
        retry: 0,
      },
    },
  });
}
