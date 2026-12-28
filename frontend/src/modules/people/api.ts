import { useQuery } from "@tanstack/react-query";
import { get } from "@/lib/api";
import type { User } from "@/types";

export interface CashierPreview { domain: string; number: number; login_id: string }
export interface Credentials { name: string; loginId: string; password: string }

/** What the next cashier's login id will look like (sam0001@rs.com) while the admin types the name. */
export const useCashierPreview = (name: string) =>
  useQuery({ queryKey: ["cashier-preview", name.trim().split(/\s+/)[0] ?? ""], queryFn: () => get<CashierPreview>(`/accounts/cashiers/?name=${encodeURIComponent(name.trim())}`) });

export const usePeople = () => useQuery({ queryKey: ["users"], queryFn: () => get<{ users: User[] }>("/accounts/users/") });

/** The words the admin sends to the cashier: who, how to sign in, and the one-time password. */
export function credentialsText(c: Credentials, origin: string): string {
  return [`Derive POS login for ${c.name}`, `Login id: ${c.loginId}`, `Password: ${c.password} (you will be asked to change it at your first sign-in)`, `Open: ${origin}`].join("\n");
}

/** People who signed up on the web page, proved their email, and wait for the owner. */
export const useAccessRequests = () =>
  useQuery({ queryKey: ["access-requests"], queryFn: () => get<{ requests: User[] }>("/accounts/access-requests/"), refetchInterval: 15000 });
