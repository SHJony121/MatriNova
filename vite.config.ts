import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
export default defineConfig({
  plugins: [react()],
  optimizeDeps: { entries: ["index.html"] },
  server: {
    host: "0.0.0.0",
    // Only the website's own files: watching the Python environments and datasets freezes the server.
    watch: {
      ignored: ["**/.venv*/**", "**/anemia_resource/**", "**/backend/**", "**/outputs/**", "**/tmp/**"],
    },
    fs: {
      deny: [
        ".env",
        ".env.*",
        "*.{crt,pem}",
        "**/.git/**",
        "**/.venv/**",
        "**/anemia_resource/**",
        "**/backend/**",
        "**/tmp/**",
      ],
    },
    // One address for the browser, as in production: the login cookie covers both services.
    // Keep the browser's Host header, because the servers refuse requests from another site.
    proxy: {
      "/api/anemia": { target: "http://127.0.0.1:8000", changeOrigin: false },
      "/api": { target: "http://127.0.0.1:8001", changeOrigin: false },
    },
  },
  build: { target: "es2022" },
});
