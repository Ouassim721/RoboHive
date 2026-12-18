import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// En développement (`npm run dev`), l'API Python tourne à côté sur le port 8000.
export default defineConfig({
  plugins: [react()],
  build: { chunkSizeWarningLimit: 1500 },
  server: {
    proxy: {
      "/api": "http://127.0.0.1:8000",
      "/figures": "http://127.0.0.1:8000",
      "/ws": { target: "ws://127.0.0.1:8000", ws: true },
    },
  },
});
