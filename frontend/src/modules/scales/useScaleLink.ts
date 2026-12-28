"use client";
import { useEffect } from "react";
import { useScale } from "./scale.store";
import type { ScaleSettings } from "./api";

/** Keep the scale connection in step with the saved settings. `always` opens it even when the scale is switched off in settings (the Test screen). */
export function useScaleLink(cfg: ScaleSettings | undefined, always = false) {
  const sig = cfg ? [cfg.connection, cfg.baud, cfg.data_bits, cfg.stop_bits, cfg.parity, cfg.flow, cfg.poll_command, cfg.poll_ms, cfg.profile, cfg.unit, cfg.pattern, cfg.stable_ms, cfg.noise_g].join("|") : "";
  const on = !!cfg && (cfg.enabled || always);
  useEffect(() => {
    if (!cfg) return;
    if (on) void useScale.getState().start(cfg); else void useScale.getState().stop();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sig, on]);
}
