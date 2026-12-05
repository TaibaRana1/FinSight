import path from "path";
import type { NextConfig } from "next";

/** Pin the app root so a parent C:\Users\hp\package-lock.json cannot steal module resolution. */
const projectRoot = path.resolve(__dirname);

const nextConfig: NextConfig = {
  output: "standalone",
  outputFileTracingRoot: projectRoot,
  turbopack: {
    root: projectRoot,
  },
  typescript: {
    ignoreBuildErrors: true,
  },
  reactStrictMode: false,
  webpack: (config, { isServer }) => {
    // Ledger Excel host optionally imports worker_threads (Node tests only).
    // Keep the browser client from resolving that Node built-in.
    if (!isServer) {
      config.resolve = config.resolve ?? {};
      config.resolve.fallback = {
        ...(config.resolve.fallback ?? {}),
        worker_threads: false,
      };
      config.resolve.modules = [
        path.join(projectRoot, "node_modules"),
        ...(Array.isArray(config.resolve.modules) ? config.resolve.modules : ["node_modules"]),
      ];
    }
    return config;
  },
};

export default nextConfig;
