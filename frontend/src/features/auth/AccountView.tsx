"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { fetchCreditBalance, fetchMe } from "@/lib/api/auth";
import { getApiErrorMessage } from "@/lib/api/oraculumClient";
import { clearSession } from "@/lib/auth/session";
import { useSession } from "@/lib/auth/useSession";
import { useHydrated } from "@/lib/hooks/useHydrated";
import { clearPrivateQueryCache } from "@/lib/query/client";

function creditsLabel(balance: number): string {
  return balance === 1 ? "1 crédito disponible" : `${balance} créditos disponibles`;
}

export function AccountView() {
  const session = useSession();
  const router = useRouter();
  const queryClient = useQueryClient();
  const mounted = useHydrated();

  const hasSession = mounted && Boolean(session);

  useEffect(() => {
    if (mounted && !session) {
      router.replace("/login");
    }
  }, [mounted, session, router]);

  const meQuery = useQuery({
    queryKey: ["private", "auth", "me"],
    queryFn: ({ signal }) => fetchMe(signal),
    enabled: hasSession,
  });

  const balanceQuery = useQuery({
    queryKey: ["private", "credits", "balance"],
    queryFn: ({ signal }) => fetchCreditBalance(signal),
    enabled: hasSession,
  });

  async function handleLogout() {
    clearSession();
    await clearPrivateQueryCache(queryClient);
    router.replace("/");
  }

  if (!mounted || !session) {
    return (
      <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col px-6 pb-16 pt-6 sm:pt-10">
        <section className="panel mx-auto mt-10 w-full max-w-xl rounded-[1.75rem] p-8 text-center">
          <p className="text-sm text-mist" role="status">
            Redirigiendo al inicio de sesión…
          </p>
        </section>
      </main>
    );
  }

  const mePending = meQuery.isPending;
  const balancePending = balanceQuery.isPending;
  const balance = balanceQuery.data?.balance;

  return (
    <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col px-6 pb-16 pt-6 sm:pt-10">
      <section className="mx-auto w-full max-w-2xl">
        <p className="text-[0.68rem] font-semibold uppercase tracking-[0.28em] text-bronze">
          Tu espacio
        </p>
        <h1 className="mt-3 font-display text-4xl font-semibold tracking-tight text-parchment sm:text-5xl">
          Tu cuenta
        </h1>
        <p className="mt-4 text-sm leading-6 text-mist">
          El saldo y los datos de tu cuenta se consultan ahora mismo a FastAPI. El navegador no
          inventa créditos ni lecturas.
        </p>

        <div className="mt-8 grid gap-4 sm:grid-cols-2">
          <section aria-labelledby="account-identity" className="panel rounded-[1.5rem] p-6">
            <p className="text-[0.65rem] font-semibold uppercase tracking-[0.24em] text-bronze/80">
              Identidad
            </p>
            <h2 id="account-identity" className="mt-3 font-display text-2xl text-parchment">
              {mePending ? "Cargando…" : meQuery.data?.username ?? "Sesión iniciada"}
            </h2>
            {meQuery.isError ? (
              <div className="mt-3 space-y-2">
                <p role="alert" className="text-sm text-red-200">
                  {getApiErrorMessage(meQuery.error)}
                </p>
                <button
                  type="button"
                  className="button-ghost px-4 py-2 text-[0.65rem]"
                  onClick={() => void meQuery.refetch()}
                >
                  Reintentar
                </button>
              </div>
            ) : (
              <p className="mt-2 text-xs leading-5 text-mist/70">
                Sesión guardada solo en esta pestaña.
              </p>
            )}
          </section>

          <section aria-labelledby="account-credits" className="panel rounded-[1.5rem] p-6">
            <p className="text-[0.65rem] font-semibold uppercase tracking-[0.24em] text-bronze/80">
              Créditos
            </p>
            {balancePending ? (
              <p id="account-credits" className="mt-3 font-display text-2xl text-parchment">
                Cargando…
              </p>
            ) : balanceQuery.isError ? (
              <div id="account-credits" className="mt-3 space-y-2">
                <p role="alert" className="text-sm text-red-200">
                  {getApiErrorMessage(balanceQuery.error)}
                </p>
                <button
                  type="button"
                  className="button-ghost px-4 py-2 text-[0.65rem]"
                  onClick={() => void balanceQuery.refetch()}
                >
                  Reintentar
                </button>
              </div>
            ) : (
              <>
                <p
                  id="account-credits"
                  className="mt-3 font-display text-2xl text-parchment"
                  aria-live="polite"
                >
                  {typeof balance === "number" ? creditsLabel(balance) : "Saldo no disponible"}
                </p>
                <p className="mt-2 text-xs leading-5 text-mist/70">
                  Los pagos todavía no están disponibles. Cuando se active una pasarela, solo un
                  webhook verificado podrá acreditar créditos.
                </p>
              </>
            )}
          </section>
        </div>

        <div className="panel mt-4 flex flex-col gap-4 rounded-[1.5rem] p-6 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="text-sm text-parchment">¿Quieres seguir explorando?</p>
            <p className="mt-1 text-xs text-mist/70">
              Los modos de lectura abrirán lecturas reales cuando el backend esté listo.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link href="/#modos" className="button-ghost px-4 py-2 text-[0.65rem]">
              Ver modos
            </Link>
            <button
              type="button"
              onClick={() => void handleLogout()}
              className="button-ghost px-4 py-2 text-[0.65rem]"
            >
              Cerrar sesión
            </button>
          </div>
        </div>
      </section>
    </main>
  );
}
