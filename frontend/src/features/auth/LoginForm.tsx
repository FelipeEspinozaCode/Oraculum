"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, useSyncExternalStore, type FormEvent } from "react";

import { loginUser, type Credentials } from "@/lib/api/auth";
import { getApiErrorMessage, isApiError } from "@/lib/api/oraculumClient";
import { clearPrivateQueryCache } from "@/lib/query/client";

function loginErrorMessage(error: unknown): string {
  if (isApiError(error)) {
    if (error.status === 401) {
      return "Usuario o contraseña incorrectos.";
    }
    if (error.status === 422) {
      return "Revisa el usuario y la contraseña.";
    }
  }
  return getApiErrorMessage(error);
}

const subscribeNoop = () => () => {};

export function LoginForm() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const sessionExpired = useSyncExternalStore(
    subscribeNoop,
    () => new URLSearchParams(window.location.search).get("sesion") === "expirada",
    () => false,
  );

  const mutation = useMutation({
    mutationFn: (credentials: Credentials) => loginUser(credentials),
    onSuccess: async () => {
      await clearPrivateQueryCache(queryClient);
      router.replace("/cuenta");
    },
  });

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    mutation.mutate({ username, password });
  }

  return (
    <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col px-6 pb-16 pt-6 sm:pt-10">
      <section className="mx-auto w-full max-w-md">
        <p className="text-[0.68rem] font-semibold uppercase tracking-[0.28em] text-bronze">
          Acceso
        </p>
        <h1 className="mt-3 font-display text-4xl font-semibold tracking-tight text-parchment sm:text-5xl">
          Volver al círculo
        </h1>
        <p className="mt-4 text-sm leading-6 text-mist">
          Entra con tu cuenta para consultar tus créditos y tus lecturas. Tu sesión vive solo
          en esta pestaña.
        </p>

        <div className="panel mt-8 rounded-[1.75rem] p-6 sm:p-8">
          {sessionExpired ? (
            <p
              role="status"
              className="mb-5 rounded-2xl border border-bronze/30 bg-bronze/10 px-4 py-3 text-sm text-parchment"
            >
              Tu sesión ha caducado. Vuelve a iniciar sesión para continuar.
            </p>
          ) : null}

          <form onSubmit={handleSubmit} className="space-y-5" noValidate>
            <div>
              <label htmlFor="login-username" className="field-label">
                Usuario
              </label>
              <input
                id="login-username"
                name="username"
                type="text"
                required
                autoComplete="username"
                autoCapitalize="none"
                spellCheck={false}
                value={username}
                onChange={(event) => setUsername(event.target.value)}
                className="field-input mt-2"
                aria-describedby={mutation.isError ? "login-error" : undefined}
              />
            </div>

            <div>
              <label htmlFor="login-password" className="field-label">
                Contraseña
              </label>
              <input
                id="login-password"
                name="password"
                type="password"
                required
                autoComplete="current-password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                className="field-input mt-2"
                aria-describedby={mutation.isError ? "login-error" : undefined}
              />
            </div>

            {mutation.isError ? (
              <p
                id="login-error"
                role="alert"
                className="rounded-2xl border border-red-400/25 bg-red-950/30 px-4 py-3 text-sm text-red-100"
              >
                {loginErrorMessage(mutation.error)}
              </p>
            ) : null}

            <button
              type="submit"
              className="button-primary w-full"
              disabled={mutation.isPending}
              aria-busy={mutation.isPending}
            >
              {mutation.isPending ? "Entrando…" : "Entrar"}
            </button>
          </form>

          <p className="mt-6 text-center text-sm text-mist">
            ¿Aún no tienes cuenta?{" "}
            <Link
              href="/registro"
              className="font-semibold text-parchment underline decoration-bronze/60 underline-offset-4 transition-colors hover:decoration-bronze"
            >
              Crear una cuenta
            </Link>
          </p>
        </div>
      </section>
    </main>
  );
}
