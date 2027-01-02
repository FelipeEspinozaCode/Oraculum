"use client";

import { useSyncExternalStore } from "react";

const subscribe = () => () => {};

/** `true` en cliente tras la hidratación; `false` durante el prerender estático. */
export function useHydrated(): boolean {
  return useSyncExternalStore(
    subscribe,
    () => true,
    () => false,
  );
}
