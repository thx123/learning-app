import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // The lab loads its files relative to its own address, so it only works at /python/, with the
  // slash. Without this setting, Next.js redirects /python/ to /python.
  trailingSlash: true,
  // Files in public/ are not served for a folder's address, only for their own.
  rewrites: async () => [{ source: "/python", destination: "/python/index.html" }],
  poweredByHeader: false,
  devIndicators: false, // Its badge would cover buttons. Errors still show.
};

export default nextConfig;
