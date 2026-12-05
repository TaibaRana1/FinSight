import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  /* config options here */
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
    }
    return config;
  },
};

export default nextConfig;
