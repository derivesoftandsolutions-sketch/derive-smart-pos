// The browser only talks to this server (port 3000); every /api call is passed on to the Django backend (port 8000).
// That keeps the sign-in cookie on one address and needs no CORS set-up.
const BACKEND = process.env.BACKEND_URL || "http://127.0.0.1:8000";

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  skipTrailingSlashRedirect: true,
  // `npm run build:safe`: build in this one process (no helper processes) so the crash-avoiding Node flags apply to all of it. Some laptops crash Node (SIGSEGV) otherwise.
  ...(process.env.DSP_SAFE_BUILD ? { experimental: { webpackBuildWorker: false, cpus: 1 } } : {}),
  // The same flag turns off the on-disk webpack cache: after a crash it is left half-written ("incorrect data check") and the next start breaks on it.
  webpack: (config, { dev }) => { if (dev && process.env.DSP_SAFE_BUILD) config.cache = false; return config; },
  async rewrites() {
    // Django's addresses end with "/", and Next removes that slash when it forwards, so ask for it back explicitly.
    return [
      { source: "/api/:path*/", destination: `${BACKEND}/api/:path*/` },
      { source: "/api/:path*", destination: `${BACKEND}/api/:path*/` },
    ];
  },
};

export default nextConfig;
