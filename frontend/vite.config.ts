import { fileURLToPath, URL } from "node:url";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "vite";

/**
 * In development the frontend runs on :5173 and the API on :8000.
 * The proxy avoids CORS and lets the browser call `/api/...` as if
 * everything came from the same origin.
 *
 * `/docs` is not proxied: it is the app's own documentation page. The API's
 * Swagger is still at http://localhost:8000/docs.
 */
export default defineConfig({
  base: process.env.BASE_PATH ?? "/",
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  server: {
    port: 5173,
    proxy: {
      "/api": { target: "http://localhost:8000", changeOrigin: true },
      "/openapi.json": { target: "http://localhost:8000", changeOrigin: true },
    },
  },
});
