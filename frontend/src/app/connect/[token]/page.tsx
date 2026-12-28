"use client";
import { use, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { CheckCircle2, Loader2, XCircle } from "lucide-react";
import { motion } from "framer-motion";
import { fadeUp } from "@/lib/motion";
import { ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Logo } from "@/components/shared/Logo";
import { claimLink } from "@/modules/counters/api";

/** A phone, tablet or monitor opens the owner's link here. It is connected as a billing counter, then goes on to the sign-in page. */
export default function ConnectPage({ params }: { params: Promise<{ token: string }> }) {
  const { token } = use(params);
  const router = useRouter();
  const [state, setState] = useState<{ ok: true; name: string; daily: boolean } | { ok: false; message: string } | null>(null);
  const started = useRef(false);
  useEffect(() => {
    if (started.current) return;
    started.current = true;
    claimLink(token).then((r) => setState({ ok: true, name: r.counter.name, daily: r.counter.daily }))
      .catch((e) => setState({ ok: false, message: e instanceof ApiError ? e.message : "Could not connect. Check the Wi-Fi and try again." }));
  }, [token]);
  useEffect(() => { if (state?.ok) { const t = setTimeout(() => router.replace("/auth"), 2500); return () => clearTimeout(t); } }, [state, router]);

  return (
    <div className="flex min-h-screen items-center justify-center bg-gray-100 p-4 dark:bg-gray-900">
      <motion.div {...fadeUp} className="w-full max-w-md">
        <Card data-testid="connect-card">
          <CardHeader className="items-center text-center">
            <div className="mb-2 flex justify-center"><Logo className="h-12 w-12 text-xl" /></div>
            {!state ? <><Loader2 className="h-8 w-8 animate-spin text-muted-foreground" /><CardTitle className="text-xl">Connecting…</CardTitle></>
              : state.ok ? <><CheckCircle2 className="h-10 w-10 text-emerald-500" /><CardTitle className="text-xl" data-testid="connected-name">Connected as {state.name}</CardTitle>
                <CardDescription>{state.daily ? "This device stays connected every day." : "This device stays connected until midnight."} Taking you to sign in…</CardDescription></>
              : <><XCircle className="h-10 w-10 text-destructive" /><CardTitle className="text-xl">Could not connect</CardTitle><CardDescription data-testid="connect-error">{state.message}</CardDescription></>}
          </CardHeader>
          {state?.ok && <CardContent><Button className="w-full" onClick={() => router.replace("/auth")}>Sign in now</Button></CardContent>}
        </Card>
      </motion.div>
    </div>
  );
}
