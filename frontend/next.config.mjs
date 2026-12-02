const origin = process.env.API_ORIGIN || "http://127.0.0.1:8101";
export default {
  output: process.env.STANDALONE === "1" ? "standalone" : undefined,
  async rewrites() {
    return [{ source: "/api/:path*", destination: origin + "/api/:path*" }];
  },
};
