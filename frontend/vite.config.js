import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { VitePWA } from "vite-plugin-pwa";

const pwaConfig = VitePWA({
  registerType: "autoUpdate",
  includeAssets: ["favicon.ico", "robots.txt"],
  manifest: {
    name: "Manipulai Trade Control",
    short_name: "Manipulai",
    start_url: "/",
    scope: "/",
    display: "standalone",
    theme_color: "#0b1220",
    background_color: "#0b1220",
    description: "Trading bot control interface for Manipulai.",
    icons: [
      {
        src: "/icons/icon-192.png",
        sizes: "192x192",
        type: "image/png",
      },
      {
        src: "/icons/icon-512.png",
        sizes: "512x512",
        type: "image/png",
      },
    ],
  },
  workbox: {
    globPatterns: ["**/*.{js,css,html,woff2,png,svg,webp}"],
  },
  devOptions: {
    enabled: false,
  },
});

export default defineConfig({
  plugins: [react(), pwaConfig],
  server: {
    port: 5173,
    host: true,
    strictPort: true,
  },
});
