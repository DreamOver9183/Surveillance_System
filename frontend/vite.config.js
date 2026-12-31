import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  base: "./",
  plugins: [react()],
  server: {
    port: 5173,
    // 用 127.0.0.1：後端只綁 IPv4，localhost 可能先解析成 ::1
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
});
