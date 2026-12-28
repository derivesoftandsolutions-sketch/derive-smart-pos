"use client";
import { useEffect, useRef } from "react";

interface Options { minLength?: number; maxGapMs?: number; enabled?: boolean }

/**
 * Listens for a hand scanner (USB or Bluetooth scanners type the code very fast and finish with Enter).
 * Calls `onScan(code)` once per scan. Ignores normal typing: keys more than `maxGapMs` apart start a new word.
 * Does nothing while the person is typing in a field, so forms are never disturbed.
 * Reused by the products screen now and the POS billing screen later.
 */
export function useScanner(onScan: (code: string) => void, { minLength = 3, maxGapMs = 80, enabled = true }: Options = {}) {
  const callback = useRef(onScan);
  callback.current = onScan;

  useEffect(() => {
    if (!enabled) return;
    let buffer = "";
    let last = 0;
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement | null;
      if (el && (["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName) || el.isContentEditable)) return;
      if (e.ctrlKey || e.altKey || e.metaKey) return;
      const now = Date.now();
      if (e.key === "Enter") {
        if (buffer.length >= minLength && now - last <= maxGapMs * 3) { e.preventDefault(); callback.current(buffer); }
        buffer = "";
        return;
      }
      if (e.key.length !== 1) return;
      if (now - last > maxGapMs) buffer = "";
      buffer += e.key;
      last = now;
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [enabled, minLength, maxGapMs]);
}
