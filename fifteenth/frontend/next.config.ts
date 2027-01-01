import type { NextConfig } from "next";

const FLASK_BACKEND_URL =
  process.env.FLASK_BACKEND_URL || "http://127.0.0.1:5000";

const nextConfig: NextConfig = {
  async rewrites() {
    return [
      {
        source: "/backend-api/:path*",
        destination: `${FLASK_BACKEND_URL}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;
