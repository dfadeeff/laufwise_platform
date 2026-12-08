import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// The SPA is served by the FastAPI service (ADR-0001 D2): build straight into backend/static.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: { outDir: "../backend/static", emptyOutDir: true },
  server: { proxy: { "/api": "http://localhost:8077" } },
});
