// Starts the shop's web page (development version) over HTTPS, so a phone or tablet may use its camera live.
import { spawn } from "node:child_process";
import { ensureCerts } from "./certs.mjs";

const { key, cert } = ensureCerts();
const next = spawn(process.execPath, ["--no-opt", "--no-maglev", "--max-old-space-size=2048", new URL("../node_modules/next/dist/bin/next", import.meta.url).pathname, "dev", "-H", "0.0.0.0", "-p", "3010",
  "--experimental-https", "--experimental-https-key", key, "--experimental-https-cert", cert], { stdio: "inherit", env: { ...process.env, DSP_SAFE_BUILD: "1", NEXT_TELEMETRY_DISABLED: "1" } });
next.on("exit", (code) => process.exit(code ?? 0));
