// Serves the BUILT shop page (run `npm run build` once first) over HTTPS on port 3010. Lighter and steadier than the development server: nothing is compiled while you click.
import { readFileSync, existsSync } from "node:fs";
import { createServer } from "node:https";
import { createRequire } from "node:module";
import { ensureCerts } from "./certs.mjs";

if (!existsSync(new URL("../.next/BUILD_ID", import.meta.url))) {
  console.error("There is no build yet. Run:  npm run build   (once, a few minutes), then  npm run start:https");
  process.exit(1);
}
const next = createRequire(import.meta.url)("next");
const { key, cert } = ensureCerts();
const app = next({ dev: false, hostname: "0.0.0.0", port: 3010 });
const handle = app.getRequestHandler();
await app.prepare();
createServer({ key: readFileSync(key), cert: readFileSync(cert) }, (req, res) => handle(req, res)).listen(3010, "0.0.0.0", () => console.log("Ready on https://localhost:3010"));
