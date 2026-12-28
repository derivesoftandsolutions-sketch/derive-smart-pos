import { create } from "zustand";
import { get, post } from "@/lib/api";
import type { SessionInfo, User } from "@/types";

/** After sign-up: `verify` means a code was emailed and must be typed before the account works. */
export interface SetupResult { verify: boolean; email?: string; sent?: boolean; dev_code?: string; expires_minutes?: number }

interface AuthState {
  loading: boolean;
  user: User | null;
  needsSetup: boolean;
  developerMode: boolean;
  refresh: () => Promise<void>;
  login: (email: string, password: string, as: "user" | "developer") => Promise<void>;
  quickLogin: (as: "developer") => Promise<void>;   // the only one-click door; everyone else signs in with an email and a password
  setup: (email: string, displayName: string, password: string) => Promise<SetupResult>;
  logout: () => Promise<void>;
  can: (permission: string) => boolean;
}

export const useAuth = create<AuthState>((set, getState) => ({
  loading: true,
  user: null,
  needsSetup: false,
  developerMode: false,
  async refresh() {
    try {
      const s = await get<SessionInfo>("/accounts/session/");
      set({ user: s.user, needsSetup: s.needs_setup, developerMode: s.developer_mode, loading: false });
    } catch {
      set({ user: null, loading: false });
    }
  },
  async login(email, password, as) {
    const r = await post<{ user: User }>("/accounts/login/", { email, password, as });
    set({ user: r.user });
  },
  async quickLogin(as) {
    const r = await post<{ user: User }>("/accounts/dev-login/", { as });
    set({ user: r.user });
  },
  async setup(email, displayName, password) {
    const r = await post<{ user?: User } & SetupResult>("/accounts/setup/", { email, display_name: displayName, password });
    if (r.verify || !r.user) return { verify: true, email: r.email, sent: r.sent, dev_code: r.dev_code, expires_minutes: r.expires_minutes };
    set({ user: r.user, needsSetup: false });
    return { verify: false };
  },
  async logout() {
    try {
      await post("/accounts/logout/");
    } finally {
      set({ user: null });
    }
  },
  can(permission) {
    const p = getState().user?.permissions ?? [];
    return p.includes("*") || p.includes(permission);
  },
}));

/** Where each role lands after signing in. */
export function homeFor(user: User): string {
  return user.role === "cashier" ? "/cashier/pos" : "/admin/dashboard";
}
