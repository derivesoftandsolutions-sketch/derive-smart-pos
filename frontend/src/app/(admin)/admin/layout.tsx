"use client";
import { useState } from "react";
import { Menu } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { AdminSidebarContent } from "@/components/admin/AdminSidebarContent";
import { Logo } from "@/components/shared/Logo";

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="min-h-screen bg-background">
      <div className={cn("fixed inset-y-0 left-0 z-40 hidden lg:block", collapsed ? "w-20" : "w-64")}>
        <AdminSidebarContent isCollapsed={collapsed} onCollapseToggle={() => setCollapsed((c) => !c)} />
      </div>

      <header className="sticky top-0 z-30 flex items-center gap-3 border-b bg-background/80 px-4 py-3 backdrop-blur lg:hidden">
        <Button variant="ghost" size="icon" aria-label="Open menu" onClick={() => setMobileOpen(true)}><Menu className="h-5 w-5" /></Button>
        <Logo className="h-7 w-7" /><span className="font-semibold">Derive POS</span>
      </header>
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 bg-black/50" onClick={() => setMobileOpen(false)} />
          <div className="relative w-64"><AdminSidebarContent isCollapsed={false} onCollapseToggle={() => setMobileOpen(false)} onNavigate={() => setMobileOpen(false)} /></div>
        </div>
      )}

      <main className={cn("p-4 transition-all duration-500 sm:p-6", collapsed ? "lg:ml-20" : "lg:ml-64")}>{children}</main>
    </div>
  );
}
