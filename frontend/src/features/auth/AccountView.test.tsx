import { QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { AccountView } from "@/features/auth/AccountView";
import { getAccessToken, saveSession } from "@/lib/auth/session";
import { createQueryClient } from "@/lib/query/client";

const router = vi.hoisted(() => ({
  replace: vi.fn(),
  push: vi.fn(),
  prefetch: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => router,
}));

function jsonResponse(status: number, body: unknown) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" },
  });
}

function renderView() {
  const queryClient = createQueryClient();
  const result = render(
    <QueryClientProvider client={queryClient}>
      <AccountView />
    </QueryClientProvider>,
  );
  return { queryClient, ...result };
}

describe("AccountView", () => {
  let fetchMock: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "https://api.oraculum.test");
    sessionStorage.clear();
    localStorage.clear();
    router.replace.mockReset();
    router.push.mockReset();
    fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
    sessionStorage.clear();
  });

  it("carga identidad y saldo desde TanStack Query y permite cerrar sesión", async () => {
    saveSession({ accessToken: "jwt", expiresInSeconds: 3600 });
    fetchMock.mockImplementation((input: string) => {
      if (input.endsWith("/api/auth/me")) {
        return Promise.resolve(jsonResponse(200, { username: "ada" }));
      }
      if (input.endsWith("/api/v1/credits/balance")) {
        return Promise.resolve(jsonResponse(200, { balance: 7 }));
      }
      return Promise.reject(new Error(`URL inesperada: ${input}`));
    });
    const user = userEvent.setup();
    const { queryClient } = renderView();

    expect(await screen.findByText("ada")).toBeInTheDocument();
    expect(await screen.findByText("7 créditos disponibles")).toBeInTheDocument();
    expect(queryClient.getQueryData(["private", "auth", "me"])).toEqual({ username: "ada" });

    await user.click(screen.getByRole("button", { name: "Cerrar sesión" }));

    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/"));
    expect(getAccessToken()).toBeNull();
    expect(queryClient.getQueryData(["private", "auth", "me"])).toBeUndefined();
    expect(queryClient.getQueryData(["private", "credits", "balance"])).toBeUndefined();
  });

  it("redirige a /login cuando no hay sesión", async () => {
    renderView();

    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/login"));
    expect(screen.queryByText("Tu cuenta")).not.toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("muestra error de permisos sin cerrar la sesión", async () => {
    saveSession({ accessToken: "jwt", expiresInSeconds: 3600 });
    fetchMock.mockImplementation((input: string) => {
      if (input.endsWith("/api/auth/me")) {
        return Promise.resolve(jsonResponse(200, { username: "ada" }));
      }
      return Promise.resolve(jsonResponse(403, { detail: "Acceso restringido" }));
    });
    renderView();

    expect(await screen.findByText("Acceso restringido")).toBeInTheDocument();
    expect(getAccessToken()).toBe("jwt");
    expect(router.replace).not.toHaveBeenCalled();
  });
});
