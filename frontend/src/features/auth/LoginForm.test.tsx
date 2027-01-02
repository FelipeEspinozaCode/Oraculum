import { QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { LoginForm } from "@/features/auth/LoginForm";
import { createQueryClient } from "@/lib/query/client";

const router = vi.hoisted(() => ({
  replace: vi.fn(),
  push: vi.fn(),
  prefetch: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => router,
}));

function jsonResponse(status: number, body: unknown, headers: Record<string, string> = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json", ...headers },
  });
}

function renderForm() {
  const queryClient = createQueryClient();
  return render(
    <QueryClientProvider client={queryClient}>
      <LoginForm />
    </QueryClientProvider>,
  );
}

describe("LoginForm", () => {
  let fetchMock: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "https://api.oraculum.test");
    sessionStorage.clear();
    localStorage.clear();
    router.replace.mockReset();
    router.push.mockReset();
    window.history.replaceState({}, "", "/login");
    fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
    sessionStorage.clear();
  });

  it("inicia sesión, guarda el JWT y navega a /cuenta", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse(200, {
        access_token: "token-123",
        token_type: "bearer",
        expires_in: 3600,
      }),
    );
    const user = userEvent.setup();
    renderForm();

    await user.type(screen.getByLabelText("Usuario"), "ada");
    await user.type(screen.getByLabelText("Contraseña"), "correct horse");
    await user.click(screen.getByRole("button", { name: "Entrar" }));

    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/cuenta"));
    expect(sessionStorage.getItem("oraculum.session")).toContain("token-123");
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toContain("/api/auth/login");
    expect(init.body).toBeInstanceOf(URLSearchParams);
  });

  it("muestra un 401 como error local sin navegar ni cerrar sesión", async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse(401, { detail: "Credenciales inválidas" }));
    const user = userEvent.setup();
    renderForm();

    await user.type(screen.getByLabelText("Usuario"), "ada");
    await user.type(screen.getByLabelText("Contraseña"), "incorrecta");
    await user.click(screen.getByRole("button", { name: "Entrar" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Usuario o contraseña incorrectos.",
    );
    expect(router.replace).not.toHaveBeenCalled();
    expect(sessionStorage.getItem("oraculum.session")).toBeNull();
  });

  it("muestra el aviso de sesión caducada desde la query string", async () => {
    window.history.replaceState({}, "", "/login?sesion=expirada");
    renderForm();

    expect(await screen.findByRole("status")).toHaveTextContent("Tu sesión ha caducado");
  });

  it("muestra la espera de un 429 con Retry-After", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse(429, { detail: "Límite" }, { "Retry-After": "9" }),
    );
    const user = userEvent.setup();
    renderForm();

    await user.type(screen.getByLabelText("Usuario"), "ada");
    await user.type(screen.getByLabelText("Contraseña"), "correct horse");
    await user.click(screen.getByRole("button", { name: "Entrar" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("9 s");
  });
});
