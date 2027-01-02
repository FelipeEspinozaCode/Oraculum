"use client";

import { useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { clearSession } from "@/lib/auth/session";
import { useSession } from "@/lib/auth/useSession";
import { clearPrivateQueryCache } from "@/lib/query/client";

export function SiteHeader() {
  const session = useSession();
  const router = useRouter();
  const queryClient = useQueryClient();

  async function handleLogout() {
    clearSession();
    await clearPrivateQueryCache(queryClient);
    router.replace("/");
  }

  return (
    <header className="mx-auto flex w-full max-w-6xl items-center justify-between gap-3 px-6 py-6 sm:py-8">
      <Link
        href="/"
        className="group inline-flex items-center gap-3 rounded-full py-1 pr-2 text-parchment/90 transition-colors duration-300 hover:text-parchment"
      >
        <svg
          aria-hidden="true"
          viewBox="0 0 32 32"
          className="size-7 text-bronze transition-transform duration-500 ease-out group-hover:rotate-45"
          fill="none"
        >
          <path d="M16 2 30 16 16 30 2 16Z" stroke="currentColor" strokeWidth="1.2" />
          <path
            d="M16 8.5 23.5 16 16 23.5 8.5 16Z"
            stroke="currentColor"
            strokeWidth="1"
            opacity="0.7"
          />
          <circle cx="16" cy="16" r="2" fill="currentColor" />
        </svg>
        <span className="font-display text-sm font-semibold tracking-[0.34em]">ORACULUM</span>
      </Link>

      <nav aria-label="Navegación principal" className="flex items-center gap-2 sm:gap-3">
        <Link
          href="/#modos"
          className="hidden rounded-full border border-white/10 px-4 py-2 text-[0.68rem] font-semibold uppercase tracking-[0.2em] text-mist transition-colors duration-300 hover:border-bronze/50 hover:text-parchment lg:inline-flex"
        >
          Los tres modos
        </Link>

        {session ? (
          <>
            <Link
              href="/cuenta"
              className="rounded-full border border-white/10 px-3.5 py-2 text-[0.68rem] font-semibold uppercase tracking-[0.18em] text-parchment transition-colors duration-300 hover:border-bronze/50"
            >
              Mi cuenta
            </Link>
            <button
              type="button"
              onClick={() => void handleLogout()}
              className="rounded-full border border-white/10 px-3.5 py-2 text-[0.68rem] font-semibold uppercase tracking-[0.18em] text-mist transition-colors duration-300 hover:border-bronze/50 hover:text-parchment"
            >
              Salir
            </button>
          </>
        ) : (
          <>
            <Link
              href="/login"
              className="rounded-full border border-white/10 px-3.5 py-2 text-[0.68rem] font-semibold uppercase tracking-[0.18em] text-parchment transition-colors duration-300 hover:border-bronze/50"
            >
              Entrar
            </Link>
            <Link
              href="/registro"
              className="rounded-full border border-bronze/50 bg-bronze/10 px-3.5 py-2 text-[0.68rem] font-semibold uppercase tracking-[0.18em] text-parchment transition-colors duration-300 hover:border-bronze hover:bg-bronze/20"
            >
              Crear cuenta
            </Link>
          </>
        )}
      </nav>
    </header>
  );
}
