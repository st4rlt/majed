// All backend calls go through here. The token is kept in localStorage; the server checks every role.
import { API_URL } from "./config";
import type { ApiErrorBody, LoginResult, Me } from "./types";

export const TOKEN_KEY = "majed.token";

export class ApiError extends Error {
  constructor(public status: number, message: string, public fields?: string[]) {
    super(message);
  }
}

export function getToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setToken(token: string | null) {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {}
}

/** Called when the server says the session is over (401): the auth store logs out. */
let onUnauthorized: (() => void) | null = null;
export function setUnauthorizedHandler(fn: () => void) {
  onUnauthorized = fn;
}

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, { ...init, headers });
  } catch {
    throw new ApiError(0, "Serveur indisponible");
  }
  if (!res.ok) {
    const body = (await res.json().catch(() => null)) as ApiErrorBody | null;
    if (res.status === 401 && token) {
      setToken(null);
      onUnauthorized?.();
    }
    // The server already sends a short message for the user; anything else gets a generic one.
    const msg = typeof body?.error === "string" && body.error.length < 300 ? body.error : "Erreur";
    throw new ApiError(res.status, res.status >= 500 ? "Erreur du serveur, réessayez." : msg, body?.fields);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const get = <T>(path: string) => request<T>(path);
export const post = <T>(path: string, body?: unknown) =>
  request<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });
export const patch = <T>(path: string, body: unknown) =>
  request<T>(path, { method: "PATCH", body: JSON.stringify(body) });
export const upload = <T>(path: string, file: File) => {
  const fd = new FormData();
  fd.append("file", file);
  return request<T>(path, { method: "POST", body: fd });
};

/** Query string from an object, skipping empty values. */
export function qs(params: Record<string, string | number | boolean | null | undefined>): string {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== "") p.set(k, String(v));
  const s = p.toString();
  return s ? `?${s}` : "";
}

export async function login(email: string, password: string): Promise<Me> {
  const r = await request<LoginResult>("/auth/login", { method: "POST", body: JSON.stringify({ email, password }) });
  setToken(r.token);
  return r.user;
}

export const getMe = () => request<Me>("/me");
export const health = () => request<{ status: string }>("/health");

/** Friendly text for any thrown value (never a raw error / stack trace). */
export function errorText(e: unknown): string {
  if (e instanceof ApiError) return e.status === 0 ? "Serveur indisponible — vérifiez que l'API tourne." : e.message;
  return "Une erreur est survenue.";
}
