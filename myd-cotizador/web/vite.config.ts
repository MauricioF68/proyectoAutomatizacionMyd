import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// En desarrollo, /api va a la API de Python (python scripts/api.py, puerto 8010).
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { port: 5173, proxy: { "/api": process.env.MYD_API_URL ?? "http://127.0.0.1:8010" } },
});
