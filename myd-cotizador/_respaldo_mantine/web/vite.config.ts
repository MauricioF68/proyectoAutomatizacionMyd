import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// En desarrollo, /api se reenvía a la API FastAPI (make api, puerto 8000): sin CORS y con una sola URL.
// Si el 8000 está ocupado, levanta la API en otro puerto y define MYD_API_URL (p. ej. http://localhost:8010).
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { "/api": process.env.MYD_API_URL ?? "http://localhost:8000" } },
});
