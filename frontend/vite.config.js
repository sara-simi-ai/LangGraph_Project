// vite.config.js — הגדרות Vite
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,          // פורט הפרונטאנד
    // Proxy: מעביר בקשות /api לשרת FastAPI (מונע CORS בפיתוח)
    proxy: {
      "/start":   "http://localhost:8000",
      "/approve":  "http://localhost:8000",
      "/session":  "http://localhost:8000",
    },
  },
});
