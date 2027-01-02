import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  SESSION_STORAGE_KEY,
  clearSession,
  getAccessToken,
  getSessionSnapshot,
  saveSession,
  subscribeSession,
} from "./session";

describe("session", () => {
  beforeEach(() => {
    sessionStorage.clear();
    localStorage.clear();
  });

  afterEach(() => {
    vi.useRealTimers();
    sessionStorage.clear();
    localStorage.clear();
  });

  it("guarda el JWT solo en sessionStorage con caducidad", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2027-01-02T10:00:00Z"));

    saveSession({ accessToken: "jwt.token.value", expiresInSeconds: 3600 });

    expect(getAccessToken()).toBe("jwt.token.value");
    expect(getSessionSnapshot()?.accessToken).toBe("jwt.token.value");
    expect(sessionStorage.getItem(SESSION_STORAGE_KEY)).toContain("jwt.token.value");
    expect(localStorage.length).toBe(0);
  });

  it("deja de devolver el token cuando la sesión caduca y limpia el almacenamiento", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2027-01-02T10:00:00Z"));

    saveSession({ accessToken: "short-lived", expiresInSeconds: 1 });
    vi.advanceTimersByTime(1001);

    expect(getSessionSnapshot()).toBeNull();
    expect(getAccessToken()).toBeNull();
    expect(sessionStorage.getItem(SESSION_STORAGE_KEY)).toBeNull();
  });

  it("limpia la sesión y notifica a los suscriptores", () => {
    const listener = vi.fn();
    const unsubscribe = subscribeSession(listener);

    saveSession({ accessToken: "jwt", expiresInSeconds: 60 });
    expect(listener).toHaveBeenCalledTimes(1);

    clearSession();
    expect(getAccessToken()).toBeNull();
    expect(sessionStorage.getItem(SESSION_STORAGE_KEY)).toBeNull();
    expect(listener).toHaveBeenCalledTimes(2);

    unsubscribe();
    saveSession({ accessToken: "jwt-2", expiresInSeconds: 60 });
    expect(listener).toHaveBeenCalledTimes(2);
  });

  it("ignora contenido corrupto en sessionStorage", () => {
    sessionStorage.setItem(SESSION_STORAGE_KEY, "{no-es-json");

    expect(getSessionSnapshot()).toBeNull();
    expect(getAccessToken()).toBeNull();
  });
});
