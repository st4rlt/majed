// All backend calls go through here. The token is kept in localStorage; the server checks every role.
import { API_URL } from "./config";
import type { ApiErrorBody, LoginResult, Me } from "./types";

const TOKEN_KEY = "majed.token";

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
    if (res.status === 401) setToken(null);
    throw new ApiError(res.status, body?.error ?? "Erreur", body?.fields);
  }
  return (await res.json()) as T;
}

export async function login(email: string, password: string): Promise<Me> {
  const r = await request<LoginResult>("/auth/login", { method: "POST", body: JSON.stringify({ email, password }) });
  setToken(r.token);
  return r.user;
}

export const getMe = () => request<Me>("/me");
export const health = () => request<{ status: string }>("/health");
