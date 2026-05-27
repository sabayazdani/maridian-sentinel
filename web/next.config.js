/** @type {import('next').NextConfig} */
const path = require("path");

const nextConfig = {
  reactStrictMode: true,
  webpack(config) {
    // Mirror the @shared/* path alias from tsconfig.json so webpack
    // can resolve imports like `from "@shared/contracts"` at build time.
    config.resolve.alias["@shared"] = path.resolve(__dirname, "../shared");
    return config;
  },
};

module.exports = nextConfig;
