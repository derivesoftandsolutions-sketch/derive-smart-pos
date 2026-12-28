"use client";
import { useEffect } from "react";
import { usePathname, useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";
import { homeFor, useAuth } from "@/store/auth.store";

/** Sends people to the right place: signed out -> /auth, signed in on /auth -> their home, first sign-in with a given password -> /change-password, cashier in /admin -> POS. */
export function AuthGuard({ children }: { children: React.ReactNode }) {
  const { loading, user, refresh } = useAuth();
  const pathname = usePathname();
  const router = useRouter();

  useEffect(() => { void refresh(); }, [refresh]);

  useEffect(() => {
    if (loading) return;
    const onAuth = pathname.startsWith("/auth");
    if (pathname.startsWith("/connect/")) return;          // a device opening its counter link: nobody is signed in yet
    if (!user && !onAuth) router.replace("/auth");
    else if (user?.must_change_password && pathname !== "/change-password") router.replace("/change-password");   // nothing else opens until they choose a password
    else if (user && !user.must_change_password && pathname === "/change-password") router.replace(homeFor(user));
    else if (user && pathname === "/change-password") return;
    else if (user && (onAuth || pathname === "/")) router.replace(homeFor(user));
    else if (user?.role === "cashier" && pathname.startsWith("/admin")) router.replace("/cashier/pos");
  }, [loading, user, pathname, router]);

  if (loading || (!user && !pathname.startsWith("/auth") && !pathname.startsWith("/connect/"))) {
    return <div className="flex min-h-screen items-center justify-center"><Loader2 className="h-6 w-6 animate-spin text-muted-foreground" /></div>;
  }
  return <>{children}</>;
}
