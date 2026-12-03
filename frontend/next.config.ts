import type { NextConfig } from "next";

// In development the browser talks only to Next.js (same origin), and Next forwards /api/* to Flask.
// Same origin means no CORS configuration is needed. For production see Phase 19 (nginx).
const BACKEND = process.env.BACKEND_URL ?? "http://127.0.0.1:5000";
const isDev = process.env.NODE_ENV !== "production";

// Content-Security-Policy: the browser refuses to load or run anything not listed here.
// If a script is injected into a page (XSS), this limits what it can do, including where it can
// send a stolen token. What each line means:
//  - default-src 'self'      everything comes from our own origin unless a rule below says otherwise
//  - script-src              our own scripts. Next.js writes small inline scripts to start the page, so
//                            'unsafe-inline' is needed. This WEAKENS XSS protection. The strong fix is a
//                            per-request nonce (middleware), planned for the Docker/nginx phase.
//                            Development also needs 'unsafe-eval' (hot reload); production does not.
//  - style-src 'unsafe-inline' React and Tailwind set inline styles
//  - connect-src 'self'      fetch() may only call our own origin (that is the /api proxy)
//  - frame-ancestors 'none'  nobody can put this site inside an <iframe> (clickjacking)
//  - object-src 'none', base-uri 'self', form-action 'self'  close three older attack routes
const csp = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${isDev ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self' data:",
  `connect-src 'self'${isDev ? " ws: wss:" : ""}`,
  "frame-ancestors 'none'",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
].join("; ");

const securityHeaders = [
  { key: "Content-Security-Policy", value: csp },
  { key: "X-Content-Type-Options", value: "nosniff" }, // do not guess a file's type
  { key: "X-Frame-Options", value: "DENY" }, // older browsers' version of frame-ancestors
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
];

const nextConfig: NextConfig = {
  output: "standalone", // Docker image: a small self-contained server (see frontend/Dockerfile)
  poweredByHeader: false, // do not announce the framework in every response
  // Tailwind v4 needs this loader under Turbopack. Without it the page renders with no styling.
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${BACKEND}/api/:path*` }];
  },
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
};

export default nextConfig;
