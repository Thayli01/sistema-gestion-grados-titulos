import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// En desarrollo, /api/ se reenvía al backend para conservar el mismo origen que da el proxy
// inverso en Docker (cookie de sesión de primera parte y CSRF; research R3, R16).
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": { target: process.env.VITE_BACKEND_URL ?? "http://localhost:8000", changeOrigin: false },
    },
  },
  build: {
    outDir: "dist",
    sourcemap: false,
  },
});
