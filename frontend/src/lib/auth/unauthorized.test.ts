import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { createQueryClient } from "@/lib/query/client";

import { getAccessToken, saveSession } from "./session";
import { createUnauthorizedHandler, isAuthPath } from "./unauthorized";

describe("createUnauthorizedHandler", () => {
  beforeEach(() => {
    sessionStorage.clear();
    localStorage.clear();
  });

  afterEach(() => {
    sessionStorage.clear();
  });

  it("cancela queries, vacía la caché, limpia sesión y redirige una sola vez", async () => {
    const queryClient = createQueryClient();
    queryClient.setQueryData(["private", "auth", "me"], { username: "ada" });
    const cancelSpy = vi.spyOn(queryClient, "cancelQueries");
    const clearSpy = vi.spyOn(queryClient, "clear");
    const navigate = vi.fn();
    saveSession({ accessToken: "jwt", expiresInSeconds: 3600 });

    const handler = createUnauthorizedHandler(queryClient, {
      navigate,
      getPathname: () => "/cuenta",
    });

    await handler();
    await handler();

    expect(getAccessToken()).toBeNull();
    expect(queryClient.getQueryData(["private", "auth", "me"])).toBeUndefined();
    expect(cancelSpy).toHaveBeenCalled();
    expect(clearSpy).toHaveBeenCalled();
    expect(navigate).toHaveBeenCalledTimes(1);
    expect(navigate).toHaveBeenCalledWith("/login?sesion=expirada");
  });

  it("en /login y /registro limpia estado pero no redirige", async () => {
    const queryClient = createQueryClient();
    queryClient.setQueryData(["private", "credits", "balance"], { balance: 3 });
    const navigate = vi.fn();
    saveSession({ accessToken: "jwt", expiresInSeconds: 3600 });

    const handler = createUnauthorizedHandler(queryClient, {
      navigate,
      getPathname: () => "/login/",
    });

    await handler();

    expect(getAccessToken()).toBeNull();
    expect(queryClient.getQueryData(["private", "credits", "balance"])).toBeUndefined();
    expect(navigate).not.toHaveBeenCalled();
  });

  it("reconoce las rutas de autenticación con o sin barra final", () => {
    expect(isAuthPath("/login")).toBe(true);
    expect(isAuthPath("/login/")).toBe(true);
    expect(isAuthPath("/registro")).toBe(true);
    expect(isAuthPath("/registro/")).toBe(true);
    expect(isAuthPath("/cuenta")).toBe(false);
    expect(isAuthPath("/")).toBe(false);
  });
});
