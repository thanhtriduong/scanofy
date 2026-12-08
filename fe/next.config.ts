import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Keep browser tests independent of a developer's running Next.js instance.
  distDir: process.env.SCANOFY_VIEWER_TEST === "1" ? ".next-viewer-test" : ".next",
  typescript: { tsconfigPath: process.env.SCANOFY_VIEWER_TEST === "1" ? "tsconfig.viewer.json" : "tsconfig.json" },
};

export default nextConfig;
