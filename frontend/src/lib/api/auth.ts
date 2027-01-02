import { saveSession } from "@/lib/auth/session";

import { ApiError, apiRequest } from "./oraculumClient";

export type Credentials = {
  username: string;
  password: string;
};

type TokenResponse = {
  access_token: string;
  token_type: string;
  expires_in: number;
};

export type RegisterResponse = {
  message: string;
};

export type MeResponse = {
  username: string;
};

export type CreditBalanceResponse = {
  balance: number;
};

/**
 * Inicia sesión con el formato que espera FastAPI (`x-www-form-urlencoded`) y
 * guarda el JWT en `sessionStorage`. El 401 es un error local del formulario:
 * nunca dispara el logout global.
 */
export async function loginUser(
  credentials: Credentials,
  signal?: AbortSignal,
): Promise<void> {
  const body = new URLSearchParams();
  body.set("username", credentials.username);
  body.set("password", credentials.password);

  const response = await apiRequest<TokenResponse>("/api/auth/login", {
    method: "POST",
    body,
    auth: false,
    skipUnauthorizedHandling: true,
    signal,
  });

  if (
    !response ||
    typeof response.access_token !== "string" ||
    response.access_token.length === 0 ||
    typeof response.expires_in !== "number" ||
    !Number.isFinite(response.expires_in)
  ) {
    throw new ApiError("La respuesta de inicio de sesión no es válida.", {
      kind: "parse",
    });
  }

  saveSession({
    accessToken: response.access_token,
    expiresInSeconds: response.expires_in,
  });
}

export async function registerUser(
  credentials: Credentials,
  signal?: AbortSignal,
): Promise<RegisterResponse> {
  const response = await apiRequest<RegisterResponse>("/api/auth/register", {
    method: "POST",
    body: { username: credentials.username, password: credentials.password },
    auth: false,
    skipUnauthorizedHandling: true,
    signal,
  });

  return response ?? { message: "Usuario registrado correctamente" };
}

export async function fetchMe(signal?: AbortSignal): Promise<MeResponse> {
  return apiRequest<MeResponse>("/api/auth/me", { signal });
}

export async function fetchCreditBalance(
  signal?: AbortSignal,
): Promise<CreditBalanceResponse> {
  return apiRequest<CreditBalanceResponse>("/api/v1/credits/balance", { signal });
}
