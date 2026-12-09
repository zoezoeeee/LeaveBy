import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { VitePWA } from "vite-plugin-pwa";

const proxy = {
  "/api": {
    target: "http://localhost:8000",
    rewrite: (p: string) => p.replace(/^\/api/, ""),
  },
};

export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: "autoUpdate",
      includeAssets: ["favicon.ico", "apple-touch-icon-180x180.png"],
      manifest: {
        name: "LeaveBy",
        short_name: "LeaveBy",
        description: "Live bus arrivals for your saved commute.",
        display: "standalone",
        start_url: "/",
        theme_color: "#0f172a",
        background_color: "#0f172a",
        icons: [
          { src: "pwa-64x64.png", sizes: "64x64", type: "image/png" },
          { src: "pwa-192x192.png", sizes: "192x192", type: "image/png" },
          { src: "pwa-512x512.png", sizes: "512x512", type: "image/png" },
          {
            src: "maskable-icon-512x512.png",
            sizes: "512x512",
            type: "image/png",
            purpose: "maskable",
          },
        ],
      },
      // The app shell is cached for offline start; /api responses are never cached (they are live data).
      workbox: { navigateFallbackDenylist: [/^\/api/] },
    }),
  ],
  server: { port: 3000, strictPort: true, proxy },
  preview: { proxy, allowedHosts: [".trycloudflare.com"] },
});
