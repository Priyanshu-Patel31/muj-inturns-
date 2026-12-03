"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { setUnauthorizedHandler } from "@/lib/api/client";
import * as api from "@/lib/api/endpoints";
import type { AuthResponse, User } from "@/lib/api/types";
import { clearToken, getToken, setToken } from "./tokenStore";

type AuthState =
  | { status: "loading" } // first render, or a stored token is being checked with the server
  | { status: "anonymous" }
  | { status: "authenticated"; user: User };

interface AuthApi {
  state: AuthState;
  user: User | null;
  login: (email: string, password: string) => Promise<User>;
  registerStudent: (email: string, password: string, fullName: string) => Promise<User>;
  registerCompany: (email: string, password: string, companyName: string) => Promise<User>;
  logout: () => void;
}

const AuthContext = createContext<AuthApi | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  // Always start as "loading": the server render cannot see sessionStorage, and a different first
  // render on the client would cause a hydration mismatch.
  const [state, setState] = useState<AuthState>({ status: "loading" });

  const logout = useCallback(() => {
    clearToken();
    setState({ status: "anonymous" });
  }, []);

  // A 401 anywhere (token expired or revoked) drops the session.
  useEffect(() => {
    setUnauthorizedHandler(() => setState({ status: "anonymous" }));
    return () => setUnauthorizedHandler(null);
  }, []);

  // On first load: no token means anonymous; a token is checked with the server, which is the
  // authority on identity (we never decode the token in the browser).
  useEffect(() => {
    if (!getToken()) {
      setState({ status: "anonymous" });
      return;
    }
    const controller = new AbortController();
    api
      .getMe(controller.signal)
      .then(({ user }) => setState({ status: "authenticated", user }))
      .catch((error: unknown) => {
        if (controller.signal.aborted) return;
        console.warn("Session check failed", error instanceof Error ? error.name : "unknown");
        clearToken();
        setState({ status: "anonymous" });
      });
    return () => controller.abort();
  }, []);

  const accept = useCallback((result: AuthResponse): User => {
    setToken(result.access_token);
    setState({ status: "authenticated", user: result.user });
    return result.user;
  }, []);

  const value = useMemo<AuthApi>(
    () => ({
      state,
      user: state.status === "authenticated" ? state.user : null,
      logout,
      login: async (email, password) => accept(await api.login(email, password)),
      registerStudent: async (email, password, fullName) =>
        accept(await api.registerStudent(email, password, fullName)),
      registerCompany: async (email, password, companyName) =>
        accept(await api.registerCompany(email, password, companyName)),
    }),
    [state, logout, accept],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthApi {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside <AuthProvider>");
  return value;
}
