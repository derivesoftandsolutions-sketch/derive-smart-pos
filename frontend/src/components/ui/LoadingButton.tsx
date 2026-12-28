"use client";
import * as React from "react";
import { motion } from "framer-motion";
import { Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { glowRgb, glowShadow, pressTap, processingGlow, spinner } from "@/lib/motion";

type BaseButtonProps = React.ComponentPropsWithoutRef<typeof Button>;

interface LoadingButtonProps extends BaseButtonProps {
  isLoading?: boolean;
  loadingText?: string;
}

/**
 * The shop's action button. It glows when you point at it, and while a request runs it shows a spinner, pulses, and refuses clicks,
 * so a double click can never save twice. An onClick that returns a promise locks the button until that promise finishes.
 */
export const LoadingButton: React.FC<LoadingButtonProps> = ({ isLoading = false, loadingText = "Please wait...", children, disabled, className, variant, onClick, type = "submit", ...props }) => {
  const [busy, setBusy] = React.useState(false);
  const [hover, setHover] = React.useState(false);
  const working = isLoading || busy;
  const rgb = glowRgb[variant ?? "default"];
  const full = /\bw-full\b/.test(className ?? "");
  const grow = /\bflex-1\b/.test(className ?? "");

  // React draws "loading" a moment after the first click, so a fast double click could still get through. This lock closes at the click itself:
  // it stays shut for at least 700 ms and until the request that click started has finished.
  const locked = React.useRef(false);
  const loadingNow = React.useRef(false);
  const waiting = React.useRef(false);
  loadingNow.current = isLoading;
  React.useEffect(() => { if (!isLoading && waiting.current) { waiting.current = false; locked.current = false; } }, [isLoading]);

  const handle = (e: React.MouseEvent<HTMLButtonElement>) => {
    if (working || locked.current) return void e.preventDefault();
    locked.current = true;
    setTimeout(() => { if (loadingNow.current) waiting.current = true; else locked.current = false; }, 700);
    const out = (onClick as ((e: React.MouseEvent<HTMLButtonElement>) => unknown) | undefined)?.(e);
    if (out && typeof (out as Promise<unknown>).then === "function") {
      setBusy(true);
      (out as Promise<unknown>).finally(() => setBusy(false));
    }
  };

  return (
    <motion.span
      className={`${full ? "flex w-full" : grow ? "flex flex-1" : "inline-flex"} rounded-md`}
      {...(working ? processingGlow(rgb) : { animate: { boxShadow: glowShadow(rgb, hover && !disabled) }, transition: { duration: 0.2 } })}
      {...(working || disabled ? {} : pressTap)}
      onHoverStart={() => setHover(true)} onHoverEnd={() => setHover(false)}
    >
      <Button type={type} variant={variant} className={className} disabled={working || disabled} aria-busy={working} data-loading={working || undefined} onClick={handle} {...props}>
        {working ? (<><motion.span className="inline-flex" {...spinner}><Loader2 className="h-4 w-4" /></motion.span>{loadingText}</>) : children}
      </Button>
    </motion.span>
  );
};
