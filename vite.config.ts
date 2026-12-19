import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
export default defineConfig({
  plugins: [react()],
  server: {
    host: "0.0.0.0",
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
    proxy: {
      "/api/anemia/analyze": "http://127.0.0.1:8000",
      "/api/ppg/analyze": "http://127.0.0.1:8001",
      "/api/breathing/analyze": "http://127.0.0.1:8001",
      "/api/ocr/lab-report": "http://127.0.0.1:8001",
      "/api/sync": "http://127.0.0.1:8001",
      "/api/vouchers": "http://127.0.0.1:8001",
      "/api/supervisor": "http://127.0.0.1:8001",
      "/api/labs": "http://127.0.0.1:8001",
    },
  },
  build: { target: "es2022" },
});
