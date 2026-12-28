import { Lock } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { PosOption } from "@/modules/store/api";

interface Props extends Omit<React.ComponentProps<typeof Button>, "disabled"> {
  option?: PosOption;
  offHint: string;   // shown when the shop turned it off in Store Settings
  lockedHint: string; // shown when the plan does not include it
}

/** A button for a switchable feature. Always visible; when the shop turned it off, or the plan does not include it, it is disabled and says why. */
export function OptionButton({ option, offHint, lockedHint, children, ...rest }: Props) {
  const enabled = !!option?.enabled;
  const hint = !option ? "" : !option.allowed ? lockedHint : !option.enabled ? offHint : "";
  return (
    <span title={hint} className="inline-flex">
      <Button {...rest} disabled={!enabled} aria-label={hint ? `${rest["aria-label"] ?? ""} (${hint})`.trim() : rest["aria-label"]}>
        {children}{option && !option.allowed && <Lock className="ml-1.5 h-3 w-3" />}
      </Button>
    </span>
  );
}
