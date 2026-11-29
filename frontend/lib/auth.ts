"use client";
// Session store: who is logged in. The UI hides what a role cannot do, but the server checks every role.
import { create } from "zustand";
import { getMe, getToken, login as apiLogin, setToken, setUnauthorizedHandler, TOKEN_KEY } from "./api";
import type { Me, Role } from "./types";

interface AuthState {
  me: Me | null;
  ready: boolean; // the stored token has been checked
  restore: () => Promise<void>;
  login: (email: string, password: string) => Promise<Me>;
  logout: () => void;
}

export const useAuth = create<AuthState>((set, get) => ({
  me: null,
  ready: false,
  restore: async () => {
    if (get().ready) return;
    if (!getToken()) return set({ ready: true });
    try {
      set({ me: await getMe(), ready: true });
    } catch {
      setToken(null);
      set({ me: null, ready: true });
    }
  },
  login: async (email, password) => {
    const me = await apiLogin(email, password);
    set({ me, ready: true });
    return me;
  },
  logout: () => {
    setToken(null);
    set({ me: null });
  },
}));

setUnauthorizedHandler(() => useAuth.setState({ me: null }));

// Another tab logged in as someone else (or logged out): the token in localStorage is shared, so reload this tab
// instead of showing one user's screens with another user's token.
if (typeof window !== "undefined") {
  window.addEventListener("storage", (e) => {
    if (e.key === TOKEN_KEY && e.oldValue !== e.newValue) window.location.reload();
  });
}

export function useRole(): Role | null {
  return useAuth((s) => s.me?.role ?? null);
}

export const isManager = (r: Role | null) => r === "SUPER_ADMIN" || r === "ADMIN_DG";
