"use client";

import { QueryClientProvider } from "@tanstack/react-query";
import { MotionConfig } from "motion/react";
import { useState, type ReactNode } from "react";

import { createQueryClient } from "@/lib/query/client";

/**
 * Providers globales del cliente.
 *
 * - `reducedMotion="user"` hace que Framer Motion respete `prefers-reduced-motion`
 *   en todas las animaciones declarativas. Los Canvas y animaciones CSS deben
 *   comprobar además su propia media query.
 */
export function AppProviders({ children }: { children: ReactNode }) {
  const [queryClient] = useState(createQueryClient);

  return (
    <QueryClientProvider client={queryClient}>
      <MotionConfig reducedMotion="user">{children}</MotionConfig>
    </QueryClientProvider>
  );
}
