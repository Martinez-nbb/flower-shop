import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { api, setCsrfToken } from "./api";
import type { User } from "./types";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;

    api<{ user: User; csrf: string }>("/api/auth/me")
      .then((data) => {
        if (!active) {
          return;
        }
        setCsrfToken(data.csrf);
        setUser(data.user);
      })
      .catch(() => {
        if (active) {
          setUser(null);
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });

    const handleUnauthorized = () => setUser(null);
    window.addEventListener("shop:unauthorized", handleUnauthorized);
    return () => {
      active = false;
      window.removeEventListener("shop:unauthorized", handleUnauthorized);
    };
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const data = await api<{ user: User; csrf: string }>("/api/auth/login", {
      method: "POST",
      body: { email, password },
    });
    setCsrfToken(data.csrf);
    setUser(data.user);
  }, []);

  const logout = useCallback(async () => {
    try {
      await api<{ message: string }>("/api/auth/logout", { method: "POST" });
    } finally {
      setCsrfToken("");
      setUser(null);
    }
  }, []);

  const value = useMemo(
    () => ({ user, loading, login, logout }),
    [user, loading, login, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth должен использоваться внутри AuthProvider");
  }
  return context;
}
