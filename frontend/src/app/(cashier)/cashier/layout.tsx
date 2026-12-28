"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { LogOut } from "lucide-react";
import { useAuth } from "@/store/auth.store";
import { Button } from "@/components/ui/button";
import { ThemeToggle } from "@/components/themes/ThemeToggle";
import { Logo } from "@/components/shared/Logo";
import { UnreadBadge } from "@/components/shared/UnreadBadge";
import { ShiftChip } from "@/modules/shifts/components/ShiftChip";
import { signOffCounter, useCounterHeartbeat } from "@/modules/counters/api";

export default function CashierLayout({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const can = useAuth((s) => s.can);
  const counter = useCounterHeartbeat(!!user);
  const links = [{ href: "/cashier/pos", label: "POS" }, { href: "/cashier/invoice", label: "Invoices" }, { href: "/cashier/returns", label: "Returns" }, { href: "/cashier/shifts", label: "Shift" }, ...(can("customers.use") ? [{ href: "/cashier/customers", label: "Customers" }] : []), { href: "/cashier/message", label: "Messages" }, { href: "/cashier/dashboard", label: "Dashboard" }];
  return (
    <div className="min-h-screen bg-background">
      <header className="flex flex-wrap items-center justify-between gap-x-3 gap-y-2 border-b px-4 py-3">
        <div className="flex shrink-0 items-center gap-2"><Logo className="h-8 w-8" /><span className="font-semibold">Derive POS</span>{counter && <span className="ml-2 rounded-full bg-emerald-500/10 px-2 py-0.5 text-xs text-emerald-700 dark:text-emerald-400" data-testid="counter-badge">{counter.name}</span>}</div>
        <nav className="order-last flex w-full min-w-0 gap-1 overflow-x-auto sm:order-none sm:w-auto sm:flex-1" aria-label="Main">{links.map((l) => <Link key={l.href} href={l.href} className={`rounded-md px-3 py-1.5 text-sm ${pathname.startsWith(l.href) ? "bg-primary text-primary-foreground" : "hover:bg-muted"}`}>{l.label}{l.href === "/cashier/message" && <UnreadBadge className="ml-1.5" />}</Link>)}</nav>
        <div className="flex shrink-0 items-center gap-2 sm:gap-4">
          <ShiftChip href="/cashier/shifts" />
          <ThemeToggle />
          <span className="hidden text-sm text-muted-foreground sm:inline" data-testid="whoami">{user?.display_name}</span>
          <Button variant="ghost" size="icon" aria-label="Sign out" onClick={async () => { await signOffCounter(); await logout(); router.replace("/auth"); }}><LogOut className="h-4 w-4" /></Button>
        </div>
      </header>
      <main className="p-4 pb-20 sm:p-6 lg:pb-6">{children}</main>
    </div>
  );
}
