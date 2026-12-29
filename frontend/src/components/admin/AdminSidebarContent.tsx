"use client";
import Link from "next/link";
import { useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { motion } from "framer-motion";
import { ChevronDown, ChevronLeft, LogOut } from "lucide-react";
import { cn } from "@/lib/utils";
import { ADMIN_NAV, isGroup, type NavEntry, type NavLink } from "@/lib/nav";
import { sidebarGradient, sidebarShimmer, tap, motionTokens } from "@/lib/motion";
import { useAuth } from "@/store/auth.store";
import { Button } from "@/components/ui/button";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";
import { ThemeToggle } from "@/components/themes/ThemeToggle";
import { useConsoleMode } from "@/modules/console/api";
import { useOilSettings } from "@/modules/oilmill/api";
import { Logo } from "@/components/shared/Logo";
import { RequestsBadge } from "@/components/shared/RequestsBadge";
import { UnreadBadge } from "@/components/shared/UnreadBadge";

interface Props { isCollapsed: boolean; onCollapseToggle: () => void; onNavigate?: () => void }

export function AdminSidebarContent({ isCollapsed, onCollapseToggle, onNavigate }: Props) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, can, logout } = useAuth();
  const onConsole = useConsoleMode().data?.console === true;
  const oilAllowed = useOilSettings().data?.allowed !== false;   // the plan decides whether the oil mill menu exists
  const allowed = (l: NavLink) => (!l.console || onConsole) && (l.feature !== "oilmill" || oilAllowed) && (!l.permission || can(l.permission));
  const entries: NavEntry[] = ADMIN_NAV.flatMap((e): NavEntry[] => {
    if (!isGroup(e)) return allowed(e) ? [e] : [];
    const children = e.children.filter(allowed);
    return children.length ? [{ ...e, children }] : [];
  });
  const [openGroups, setOpenGroups] = useState<Record<string, boolean>>({});
  const isActive = (href: string) => pathname === href || pathname.startsWith(href + "/");

  const linkClass = (active: boolean, nested = false) => cn(
    "flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors",
    active ? "bg-gradient-to-r from-purple-600 to-blue-500 text-white shadow-md" : "text-gray-700 hover:bg-gray-200/70 dark:text-gray-300 dark:hover:bg-white/10",
    isCollapsed && "justify-center px-0", nested && !isCollapsed && "py-2 pl-3");
  const withTip = (name: string, node: React.ReactNode, key: string) =>
    isCollapsed ? <Tooltip key={key}><TooltipTrigger asChild>{node}</TooltipTrigger><TooltipContent side="right">{name}</TooltipContent></Tooltip> : <div key={key}>{node}</div>;

  return (
    <TooltipProvider delayDuration={0}>
      <aside className={cn("relative flex h-screen flex-col justify-between transition-all duration-500 ease-in-out", isCollapsed ? "w-20" : "w-64")}>
        <motion.div className="absolute inset-0 bg-gradient-to-b from-gray-50 via-purple-50/30 to-gray-50 dark:from-gray-950 dark:via-purple-950/20 dark:to-gray-950" {...sidebarGradient} />
        <div className="absolute inset-0 border-r border-gray-200 bg-white/50 backdrop-blur-xl dark:border-white/10 dark:bg-white/5" />
        <motion.div className="absolute inset-0 bg-gradient-to-b from-transparent via-white/10 to-transparent" {...sidebarShimmer} />

        <div className="relative z-10 flex h-full flex-col">
          <motion.div {...tap} className="absolute right-2 top-4 z-20">
            <Button variant="ghost" size="icon" onClick={onCollapseToggle} aria-label="Collapse menu"
              className="h-8 w-8 rounded-xl bg-gray-200 shadow-lg backdrop-blur-sm hover:bg-gray-300 dark:bg-white/10 dark:text-white dark:hover:bg-white/20">
              <motion.div animate={{ rotate: isCollapsed ? 180 : 0 }} transition={{ duration: motionTokens.base }}><ChevronLeft className="h-5 w-5" /></motion.div>
            </Button>
          </motion.div>

          <div className="flex items-center justify-center gap-2 border-b border-gray-200 px-4 pb-4 pt-14 dark:border-white/10">
            <Logo />
            {!isCollapsed && <span className="text-lg font-semibold tracking-tight">Derive POS</span>}
          </div>

          <nav className="min-h-0 flex-1 space-y-1 overflow-y-auto p-3">
            {entries.map((entry) => {
              if (!isGroup(entry)) {
                const { name, href, icon: Icon } = entry;
                return withTip(name, (
                  <Link href={href} onClick={onNavigate} className={linkClass(isActive(href))}><Icon className="h-5 w-5 shrink-0" />{!isCollapsed && <span className="flex-1 truncate">{name}</span>}{!isCollapsed && href === "/admin/messages" && <UnreadBadge />}{!isCollapsed && href === "/admin/manage-cashiers" && <RequestsBadge />}</Link>
                ), href);
              }
              const { name, icon: Icon, children } = entry;
              const inside = children.some((c) => isActive(c.href));
              const open = openGroups[name] ?? inside;
              // collapsed menu: a group is one icon that opens its first page
              if (isCollapsed) return withTip(name, <Link href={children[0].href} onClick={onNavigate} className={linkClass(inside)}><Icon className="h-5 w-5 shrink-0" /></Link>, name);
              return (
                <div key={name}>
                  <button type="button" onClick={() => setOpenGroups({ ...openGroups, [name]: !open })} aria-expanded={open}
                    className={cn(linkClass(false), "w-full", inside && "text-purple-700 dark:text-purple-300")}>
                    <Icon className="h-5 w-5 shrink-0" /><span className="flex-1 truncate text-left">{name}</span>
                    <ChevronDown className={cn("h-4 w-4 shrink-0 transition-transform", open && "rotate-180")} />
                  </button>
                  {open && (
                    <div className="ml-4 mt-1 space-y-1 border-l pl-2 dark:border-white/10">
                      {children.map(({ name: n, href, icon: CI }) => (
                        <Link key={href} href={href} onClick={onNavigate} className={linkClass(isActive(href), true)}><CI className="h-4 w-4 shrink-0" /><span className="flex-1 truncate">{n}</span>{href === "/admin/messages" && <UnreadBadge />}</Link>
                      ))}
                    </div>
                  )}
                </div>
              );
            })}
          </nav>

          <div className="space-y-3 border-t border-gray-200 p-3 dark:border-white/10">
            <div className={cn("flex", isCollapsed ? "justify-center" : "justify-start px-1")}><ThemeToggle /></div>
            <div className={cn("flex items-center gap-3", isCollapsed && "justify-center")}>
              <Avatar className="h-9 w-9"><AvatarFallback>{(user?.display_name || "U").slice(0, 1).toUpperCase()}</AvatarFallback></Avatar>
              {!isCollapsed && (
                <div className="min-w-0 flex-1" data-testid="whoami">
                  <p className="truncate text-sm font-medium">{user?.display_name}</p>
                  <p className="truncate text-xs capitalize text-muted-foreground">{user?.role}</p>
                </div>
              )}
              <Button variant="ghost" size="icon" aria-label="Sign out" onClick={async () => { await logout(); router.replace("/auth"); }}><LogOut className="h-4 w-4" /></Button>
            </div>
          </div>
        </div>
      </aside>
    </TooltipProvider>
  );
}
