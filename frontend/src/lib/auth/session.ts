/**
 * Único módulo autorizado para leer o escribir `sessionStorage`.
 *
 * Guarda el JWT en el almacenamiento de la pestaña (se pierde al cerrarla) y
 * notifica a los suscriptores para que cabecera y vistas reaccionen al
 * iniciar o cerrar sesión. No registra tokens ni datos de la sesión.
 */

export const SESSION_STORAGE_KEY = "oraculum.session";

export type Session = {
  accessToken: string;
  expiresAt: number;
};

export type SaveSessionInput = {
  accessToken: string;
  expiresInSeconds: number;
};

type Listener = () => void;

const listeners = new Set<Listener>();
let lastRaw: string | null | undefined;
let snapshot: Session | null = null;

function getStorage(): Storage | null {
  if (typeof window === "undefined") {
    return null;
  }

  try {
    return window.sessionStorage;
  } catch {
    return null;
  }
}

function parseSession(raw: string | null): Session | null {
  if (!raw) {
    return null;
  }

  try {
    const parsed: unknown = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object") {
      return null;
    }

    const { accessToken, expiresAt } = parsed as Partial<Session>;
    if (typeof accessToken !== "string" || accessToken.length === 0) {
      return null;
    }
    if (typeof expiresAt !== "number" || !Number.isFinite(expiresAt)) {
      return null;
    }

    return { accessToken, expiresAt };
  } catch {
    return null;
  }
}

function readRaw(): string | null {
  const storage = getStorage();
  if (!storage) {
    return null;
  }

  try {
    return storage.getItem(SESSION_STORAGE_KEY);
  } catch {
    return null;
  }
}

function refreshSnapshot(): Session | null {
  const raw = readRaw();
  if (raw !== lastRaw) {
    lastRaw = raw;
    snapshot = parseSession(raw);
  }
  return snapshot;
}

function isExpired(session: Session, now = Date.now()): boolean {
  return session.expiresAt <= now;
}

function notify() {
  for (const listener of Array.from(listeners)) {
    try {
      listener();
    } catch {
      // Un suscriptor roto no debe impedir actualizar el resto.
    }
  }
}

function writeRaw(raw: string | null) {
  const storage = getStorage();
  if (!storage) {
    lastRaw = raw;
    snapshot = parseSession(raw);
    return;
  }

  try {
    if (raw === null) {
      storage.removeItem(SESSION_STORAGE_KEY);
    } else {
      storage.setItem(SESSION_STORAGE_KEY, raw);
    }
  } catch {
    // Almacenamiento bloqueado: la sesión queda solo en memoria.
  }

  lastRaw = raw;
  snapshot = parseSession(raw);
}

/** Snapshot estable para `useSyncExternalStore`; nunca muta el almacenamiento. */
export function getSessionSnapshot(): Session | null {
  const session = refreshSnapshot();
  if (!session || isExpired(session)) {
    return null;
  }
  return session;
}

/** Snapshot del servidor/prerender estático: sin sesión. */
export function getServerSessionSnapshot(): null {
  return null;
}

export function getSession(): Session | null {
  return getSessionSnapshot();
}

export function getAccessToken(): string | null {
  const session = getSessionSnapshot();
  if (session) {
    return session.accessToken;
  }

  // Si había una sesión caducada o corrupta en almacenamiento, se limpia.
  if (lastRaw) {
    clearSession();
  }
  return null;
}

export function saveSession({ accessToken, expiresInSeconds }: SaveSessionInput): void {
  if (typeof accessToken !== "string" || accessToken.length === 0) {
    throw new Error("El token de acceso no es válido.");
  }

  const seconds =
    typeof expiresInSeconds === "number" && Number.isFinite(expiresInSeconds)
      ? Math.max(0, expiresInSeconds)
      : 0;
  const session: Session = {
    accessToken,
    expiresAt: Date.now() + seconds * 1000,
  };

  writeRaw(JSON.stringify(session));
  notify();
}

export function clearSession(): void {
  const hadSession = refreshSnapshot() !== null || readRaw() !== null;
  writeRaw(null);
  if (hadSession) {
    notify();
  }
}

export function subscribeSession(listener: Listener): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}
