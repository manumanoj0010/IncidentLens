import {
  createContext,
  useContext,
  useState,
  useCallback,
  useEffect,
  type ReactNode,
} from "react";
import { api } from "@/lib/api";
import type { User, AuthTokens, LoginPayload, RegisterPayload } from "@/types";

interface AuthContextValue {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (payload: LoginPayload) => Promise<void>;
  register: (payload: RegisterPayload) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  // Check for existing token on mount
  useEffect(() => {
    const token = localStorage.getItem("access_token");
    if (!token) {
      setIsLoading(false);
      return;
    }

    // Validate token by fetching user profile (we'll add this endpoint)
    // For now, decode JWT payload to get basic info
    try {
      const payload = JSON.parse(atob(token.split(".")[1]!));
      const exp = payload.exp * 1000;
      if (Date.now() > exp) {
        localStorage.removeItem("access_token");
        setIsLoading(false);
        return;
      }
      // Set a minimal user from token; full profile comes from API later
      setUser({
        id: payload.sub,
        email: "",
        full_name: "",
        is_active: true,
        created_at: "",
      });
    } catch {
      localStorage.removeItem("access_token");
    }
    setIsLoading(false);
  }, []);

  const login = useCallback(async (payload: LoginPayload) => {
    const tokens = await api.post<AuthTokens>("/auth/login", payload);
    localStorage.setItem("access_token", tokens.access_token);

    const jwtPayload = JSON.parse(atob(tokens.access_token.split(".")[1]!));
    setUser({
      id: jwtPayload.sub,
      email: payload.email,
      full_name: "",
      is_active: true,
      created_at: "",
    });
  }, []);

  const register = useCallback(async (payload: RegisterPayload) => {
    const newUser = await api.post<User>("/auth/register", payload);
    // Auto-login after register
    const tokens = await api.post<AuthTokens>("/auth/login", {
      email: payload.email,
      password: payload.password,
    });
    localStorage.setItem("access_token", tokens.access_token);
    setUser(newUser);
  }, []);

  const logout = useCallback(() => {
    localStorage.removeItem("access_token");
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: user !== null,
        isLoading,
        login,
        register,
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
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return ctx;
}
