import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { useQueryClient } from "@tanstack/react-query";
import { apiFetch, getStoredToken, setStoredToken } from "../api/client";
import type { AuthUser, DemoPersona, TokenResponse } from "../types";

interface AuthContextValue {
  user: AuthUser | null;
  isLoading: boolean;
  demoPersonas: DemoPersona[];
  login: (email: string, password: string) => Promise<void>;
  switchDemoPersona: (userId: number) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [demoPersonas, setDemoPersonas] = useState<DemoPersona[]>([]);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const queryClient = useQueryClient();

  const logout = useCallback(() => {
    setStoredToken(null);
    setUser(null);
    queryClient.clear();
  }, [queryClient]);

  useEffect(() => {
    let cancelled = false;

    async function bootstrap() {
      try {
        const personas = await apiFetch<DemoPersona[]>("/auth/demo-personas");
        if (!cancelled) {
          setDemoPersonas(personas);
        }
      } catch {
        // backend may still be starting or demo mode disabled
      }

      const existingToken = getStoredToken();
      if (!existingToken) {
        if (!cancelled) setIsLoading(false);
        return;
      }

      try {
        const me = await apiFetch<AuthUser>("/auth/me");
        if (!cancelled) {
          setUser(me);
        }
      } catch {
        setStoredToken(null);
        if (!cancelled) {
          setUser(null);
        }
      } finally {
        if (!cancelled) {
          setIsLoading(false);
        }
      }
    }

    bootstrap();

    const handleUnauthorized = () => logout();
    window.addEventListener("hrm:unauthorized", handleUnauthorized);
    return () => {
      cancelled = true;
      window.removeEventListener("hrm:unauthorized", handleUnauthorized);
    };
  }, [logout]);

  const login = useCallback(
    async (email: string, password: string) => {
      const res = await apiFetch<TokenResponse>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      setStoredToken(res.access_token);
      queryClient.clear();
      setUser(res.user);
    },
    [queryClient]
  );

  const switchDemoPersona = useCallback(
    async (userId: number) => {
      const res = await apiFetch<TokenResponse>("/auth/demo-switch", {
        method: "POST",
        body: JSON.stringify({ user_id: userId }),
      });
      setStoredToken(res.access_token);
      queryClient.clear();
      setUser(res.user);
    },
    [queryClient]
  );

  return (
    <AuthContext.Provider
      value={{
        user,
        isLoading,
        demoPersonas,
        login,
        switchDemoPersona,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside <AuthProvider>");
  }
  return ctx;
}
