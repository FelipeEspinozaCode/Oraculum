"use client";

import { QueryClientProvider } from "@tanstack/react-query";
import { MotionConfig } from "motion/react";
import { useEffect, useState, type ReactNode } from "react";

import {
  removeUnauthorizedHandler,
  setUnauthorizedHandler,
} from "@/lib/api/oraculumClient";
import { createUnauthorizedHandler } from "@/lib/auth/unauthorized";
import { createQueryClient } from "@/lib/query/client";

/**
 * Providers globales del cliente.
 *
 * - `reducedMotion="user"` hace que Framer Motion respete `prefers-reduced-motion`
 *   en todas las animaciones declarativas. Los Canvas y animaciones CSS deben
 *   comprobar además su propia media query.
 * - El handler de 401 cancela queries, vacía la caché privada y redirige una
 *   sola vez fuera de `/login` y `/registro`.
 */
export function AppProviders({ children }: { children: ReactNode }) {
  const [queryClient] = useState(createQueryClient);

  useEffect(() => {
    const handler = createUnauthorizedHandler(queryClient);
    setUnauthorizedHandler(handler);
    return () => removeUnauthorizedHandler(handler);
  }, [queryClient]);

  return (
    <QueryClientProvider client={queryClient}>
      <MotionConfig reducedMotion="user">{children}</MotionConfig>
    </QueryClientProvider>
  );
}
