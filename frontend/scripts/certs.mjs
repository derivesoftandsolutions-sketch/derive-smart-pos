// Makes (or reuses) the certificate the shop's HTTPS page uses. It names this computer's addresses, so a phone opening https://<address>:3010 gets a certificate for that address.
// Needs `openssl`, which Linux and Mac have. Each phone asks you once to trust it: Advanced, then Proceed.
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { networkInterfaces } from "node:os";

export function ensureCerts() {
  const dir = new URL("../.certs/", import.meta.url).pathname;
  const key = `${dir}key.pem`, cert = `${dir}cert.pem`, list = `${dir}addresses.txt`;
  const ips = Object.values(networkInterfaces()).flat().filter((i) => i && i.family === "IPv4" && !i.internal).map((i) => i.address).sort();
  mkdirSync(dir, { recursive: true });

  // a new certificate whenever this computer's addresses change, so the one the phone is shown always names the address it opened
  if (!existsSync(cert) || !existsSync(key) || !existsSync(list) || readFileSync(list, "utf8") !== ips.join(",")) {
    const alt = ["DNS:localhost", "DNS:derivepos.local", "IP:127.0.0.1", ...ips.map((i) => `IP:${i}`)].join(",");
    try {
      execFileSync("openssl", ["req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "825", "-subj", "/CN=Derive POS", "-addext", `subjectAltName=${alt}`, "-keyout", key, "-out", cert], { stdio: "ignore" });
    } catch {
      console.error("Could not make the certificate. Install openssl (Linux: sudo apt install openssl) and try again.");
      process.exit(1);
    }
    writeFileSync(list, ips.join(","));
    console.log(`Made a certificate for: ${["localhost", ...ips].join(", ")}`);
  }
  console.log(`\nOpen on this computer:  https://localhost:3010\nOpen on a phone:       ${ips.map((i) => `https://${i}:3010`).join("   or   ") || "(no network address found)"}\nThe phone shows a warning once: press Advanced, then Proceed. After that the camera scanner is live.\n`);


  return { key, cert, ips };
}
