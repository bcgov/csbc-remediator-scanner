import path from "node:path"
import { defineConfig } from "vite"
import react from "@vitejs/plugin-react"
import tailwindcss from "@tailwindcss/vite"

// The runtime picks a random port unless started with `python3 -m runtime serve --port N`; set CSBC_API_URL to match.
const API_URL = process.env.CSBC_API_URL || "http://127.0.0.1:8765"

export default defineConfig({
  base: "/v2/",
  server: { proxy: { "/api": { target: API_URL, changeOrigin: true } } },
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": path.resolve(__dirname, "src") } },
  build: { outDir: "../../runtime/ui_assets/v2", emptyOutDir: true },
})
