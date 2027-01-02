"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { loginUser, registerUser, type Credentials } from "@/lib/api/auth";
import { getApiErrorMessage, isApiError } from "@/lib/api/oraculumClient";
import { clearPrivateQueryCache } from "@/lib/query/client";

function registerErrorMessage(error: unknown): string {
  if (isApiError(error)) {
    if (error.status === 409) {
      return "Ese nombre de usuario no está disponible.";
    }
    if (error.status === 422) {
      return "Revisa los datos: usuario de 3 a 50 caracteres (letras, números, punto, guion o guion bajo) y contraseña de 8 a 72 caracteres.";
    }
    if (error.status === 401) {
      return "La cuenta se creó, pero no se pudo iniciar sesión. Prueba a entrar manualmente.";
    }
  }
  return getApiErrorMessage(error);
}

export function RegisterForm() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [passwordConfirm, setPasswordConfirm] = useState("");
  const [localError, setLocalError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: async (credentials: Credentials) => {
      await registerUser(credentials);
      await loginUser(credentials);
    },
    onSuccess: async () => {
      await clearPrivateQueryCache(queryClient);
      router.replace("/cuenta");
    },
  });

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (password !== passwordConfirm) {
      setLocalError("Las contraseñas no coinciden.");
      return;
    }

    setLocalError(null);
    mutation.mutate({ username: username.trim(), password });
  }

  const errorMessage = localError ?? (mutation.isError ? registerErrorMessage(mutation.error) : null);

  return (
    <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col px-6 pb-16 pt-6 sm:pt-10">
      <section className="mx-auto w-full max-w-md">
        <p className="text-[0.68rem] font-semibold uppercase tracking-[0.28em] text-bronze">
          Nuevo umbral
        </p>
        <h1 className="mt-3 font-display text-4xl font-semibold tracking-tight text-parchment sm:text-5xl">
          Crear tu cuenta
        </h1>
        <p className="mt-4 text-sm leading-6 text-mist">
          Un nombre, una contraseña y un espacio propio. El usuario no distingue mayúsculas de
          minúsculas.
        </p>

        <div className="panel mt-8 rounded-[1.75rem] p-6 sm:p-8">
          <form onSubmit={handleSubmit} className="space-y-5" noValidate>
            <div>
              <label htmlFor="register-username" className="field-label">
                Usuario
              </label>
              <input
                id="register-username"
                name="username"
                type="text"
                required
                autoComplete="username"
                autoCapitalize="none"
                spellCheck={false}
                value={username}
                onChange={(event) => setUsername(event.target.value)}
                className="field-input mt-2"
                aria-describedby="register-username-hint"
              />
              <p id="register-username-hint" className="mt-2 text-xs leading-5 text-mist/70">
                De 3 a 50 caracteres: letras, números, punto, guion o guion bajo.
              </p>
            </div>

            <div>
              <label htmlFor="register-password" className="field-label">
                Contraseña
              </label>
              <input
                id="register-password"
                name="password"
                type="password"
                required
                autoComplete="new-password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                className="field-input mt-2"
              />
              <p className="mt-2 text-xs leading-5 text-mist/70">
                Entre 8 y 72 caracteres.
              </p>
            </div>

            <div>
              <label htmlFor="register-password-confirm" className="field-label">
                Repite la contraseña
              </label>
              <input
                id="register-password-confirm"
                name="password-confirm"
                type="password"
                required
                autoComplete="new-password"
                value={passwordConfirm}
                onChange={(event) => setPasswordConfirm(event.target.value)}
                className="field-input mt-2"
              />
            </div>

            {errorMessage ? (
              <p
                id="register-error"
                role="alert"
                className="rounded-2xl border border-red-400/25 bg-red-950/30 px-4 py-3 text-sm text-red-100"
              >
                {errorMessage}
              </p>
            ) : null}

            <button
              type="submit"
              className="button-primary w-full"
              disabled={mutation.isPending}
              aria-busy={mutation.isPending}
            >
              {mutation.isPending ? "Creando cuenta…" : "Crear cuenta"}
            </button>
          </form>

          <p className="mt-6 text-center text-sm text-mist">
            ¿Ya tienes cuenta?{" "}
            <Link
              href="/login"
              className="font-semibold text-parchment underline decoration-bronze/60 underline-offset-4 transition-colors hover:decoration-bronze"
            >
              Iniciar sesión
            </Link>
          </p>
        </div>
      </section>
    </main>
  );
}
