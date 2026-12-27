import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// In development the API runs separately: `uv run uvicorn app.main:app` on port 8000.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  // small font subsets would be inlined into the stylesheet and downloaded by everyone
  build: { assetsInlineLimit: (file) => (file.endsWith('.woff2') ? false : undefined) },
  server: { proxy: { '/api': { target: 'http://localhost:8000', ws: true } } }, // ws: the live call socket
})
