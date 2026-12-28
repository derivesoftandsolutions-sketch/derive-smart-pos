// The ONE place animation is defined. Components import from here; nobody writes their own timings.
export const motionTokens = {
  fast: 0.15,
  base: 0.3,
  slow: 0.5,
  spring: { type: "spring" as const, stiffness: 300, damping: 24 },
};

export const fadeUp = {
  initial: { opacity: 0, y: 8 },
  animate: { opacity: 1, y: 0 },
  transition: { duration: motionTokens.base },
};

export const fadeIn = {
  initial: { opacity: 0 },
  animate: { opacity: 1 },
  transition: { duration: motionTokens.base },
};

export const tap = { whileHover: { scale: 1.06 }, whileTap: { scale: 0.94 } };

/** The slow purple/blue drift behind the sidebar. */
export const sidebarGradient = {
  animate: {
    background: [
      "linear-gradient(to bottom, rgb(3, 7, 18), rgb(88, 28, 135, 0.2), rgb(3, 7, 18))",
      "linear-gradient(to bottom, rgb(3, 7, 18), rgb(59, 130, 246, 0.2), rgb(3, 7, 18))",
      "linear-gradient(to bottom, rgb(3, 7, 18), rgb(88, 28, 135, 0.2), rgb(3, 7, 18))",
    ],
  },
  transition: { duration: 10, repeat: Infinity, ease: "linear" as const },
};

export const sidebarShimmer = {
  animate: { y: ["-100%", "100%"] },
  transition: { duration: 3, repeat: Infinity, repeatDelay: 2 },
};

/** Buttons: a soft glow while the pointer is over them, and a pulsing glow while a request is running. RGB triplets so one token works for every colour. */
export const glowRgb = { default: "99,102,241", destructive: "239,68,68", outline: "100,116,139", secondary: "100,116,139", ghost: "100,116,139", link: "99,102,241" } as const;
export const glowShadow = (rgb: string, on: boolean) => (on ? `0 0 18px 2px rgba(${rgb},0.45)` : `0 0 0 0 rgba(${rgb},0)`);
export const processingGlow = (rgb: string) => ({
  animate: { boxShadow: [glowShadow(rgb, false), `0 0 24px 5px rgba(${rgb},0.6)`, glowShadow(rgb, false)] },
  transition: { duration: 1.4, repeat: Infinity, ease: "easeInOut" as const },
});
export const spinner = { animate: { rotate: 360 }, transition: { duration: 0.8, repeat: Infinity, ease: "linear" as const } };
export const pressTap = { whileTap: { scale: 0.97 }, transition: motionTokens.spring };
/** A card or row that appears: used for lists and results so content does not just pop in. */
export const listItem = { initial: { opacity: 0, y: 6 }, animate: { opacity: 1, y: 0 }, transition: { duration: motionTokens.fast } };

/** An accordion body opening and closing. */
export const accordionPanel = {
  initial: { height: 0, opacity: 0 },
  animate: { height: "auto", opacity: 1 },
  exit: { height: 0, opacity: 0 },
  transition: { duration: motionTokens.base },
};
