import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// Dev port and API target are env-configurable so the dev server can dodge
// a port another app already holds:
//   VITE_PORT=5199 ARGOS_API=http://127.0.0.1:4445 npm run dev
export default defineConfig(({ mode }) => {
  const env = { ...loadEnv(mode, process.cwd(), ""), ...process.env };
  const port = Number(env.VITE_PORT) || 5173;
  const apiTarget = env.ARGOS_API || "http://127.0.0.1:4444";
  return {
    plugins: [react(), tailwindcss()],
    server: {
      host: "127.0.0.1",
      port,
      strictPort: true,
      proxy: {
        "/api": {
          target: apiTarget,
          changeOrigin: true,
        },
      },
    },
    build: {
      outDir: "dist",
      sourcemap: false,
    },
  };
});
