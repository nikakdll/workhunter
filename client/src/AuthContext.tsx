import axios from "axios";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { API_BASE_URL } from "./config";

const STORAGE_KEY = "workhunter_access_token";

export type AuthUser = {
  id: string;
  username: string;
  email: string;
};

type TokenBundle = {
  access_token: string;
  user: AuthUser;
};

type AuthModalTab = "login" | "register";

type AuthContextValue = {
  user: AuthUser | null;
  bootstrapping: boolean;
  userReady: boolean;
  login: (identifier: string, password: string) => Promise<void>;
  register: (username: string, email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  authModal: AuthModalTab | null;
  openAuthModal: (tab: AuthModalTab) => void;
  closeAuthModal: () => void;
};

const AuthContext = createContext<AuthContextValue | null>(null);

function applyAxiosAuth(token: string | null) {
  axios.defaults.withCredentials = true;
  if (token) {
    axios.defaults.headers.common.Authorization = `Bearer ${token}`;
    sessionStorage.setItem(STORAGE_KEY, token);
  } else {
    delete axios.defaults.headers.common.Authorization;
    sessionStorage.removeItem(STORAGE_KEY);
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [bootstrapping, setBootstrapping] = useState(true);
  const [authModal, setAuthModal] = useState<AuthModalTab | null>(null);

  const closeAuthModal = useCallback(() => setAuthModal(null), []);
  const openAuthModal = useCallback((tab: AuthModalTab) => setAuthModal(tab), []);

  const finalizeSession = useCallback((data: TokenBundle) => {
    applyAxiosAuth(data.access_token);
    setUser(data.user);
  }, []);

  const login = useCallback(
    async (identifier: string, password: string) => {
      const { data } = await axios.post<TokenBundle>(
        `${API_BASE_URL}/auth/login`,
        { identifier: identifier.trim(), password },
        { withCredentials: true }
      );
      finalizeSession(data);
      closeAuthModal();
    },
    [finalizeSession, closeAuthModal]
  );

  const register = useCallback(
    async (username: string, email: string, password: string) => {
      const { data } = await axios.post<TokenBundle>(
        `${API_BASE_URL}/auth/register`,
        {
          username: username.trim(),
          email: email.trim(),
          password,
        },
        { withCredentials: true }
      );
      finalizeSession(data);
      closeAuthModal();
    },
    [finalizeSession, closeAuthModal]
  );

  const logout = useCallback(async () => {
    try {
      await axios.post(`${API_BASE_URL}/auth/logout`, {}, { withCredentials: true });
    } catch {
      /* ignore */
    }
    applyAxiosAuth(null);
    setUser(null);
  }, []);

  useEffect(() => {
    let cancelled = false;

    async function bootstrap() {
      axios.defaults.withCredentials = true;
      const stored = sessionStorage.getItem(STORAGE_KEY);

      const fetchMe = async (): Promise<AuthUser | null> => {
        try {
          const me = await axios.get<AuthUser>(`${API_BASE_URL}/auth/me`);
          return me.data;
        } catch {
          return null;
        }
      };

      try {
        if (stored) {
          applyAxiosAuth(stored);
          const me = await fetchMe();
          if (!cancelled) {
            if (me) setUser(me);
            else {
              try {
                const { data } = await axios.post<TokenBundle>(
                  `${API_BASE_URL}/auth/refresh`,
                  {},
                  { withCredentials: true }
                );
                applyAxiosAuth(data.access_token);
                if (!cancelled) setUser(data.user);
              } catch {
                applyAxiosAuth(null);
                if (!cancelled) setUser(null);
              }
            }
          }
        } else {
          try {
            const { data } = await axios.post<TokenBundle>(
              `${API_BASE_URL}/auth/refresh`,
              {},
              { withCredentials: true }
            );
            finalizeSession(data);
          } catch {
            if (!cancelled) setUser(null);
          }
        }
      } finally {
        if (!cancelled) setBootstrapping(false);
      }
    }

    bootstrap();
    return () => {
      cancelled = true;
    };
  }, [finalizeSession]);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      bootstrapping,
      userReady: !bootstrapping,
      login,
      register,
      logout,
      authModal,
      openAuthModal,
      closeAuthModal,
    }),
    [
      user,
      bootstrapping,
      login,
      register,
      logout,
      authModal,
      openAuthModal,
      closeAuthModal,
    ]
  );

  return (
    <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
