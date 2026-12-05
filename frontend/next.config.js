/** @type {import('next').NextConfig} */
const gateway = process.env.GATEWAY_URL || "http://gateway:8080";

const nextConfig = {
  output: "standalone",
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${gateway}/:path*` }];
  },
};

module.exports = nextConfig;
