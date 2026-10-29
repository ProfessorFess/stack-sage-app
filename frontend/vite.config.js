import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    port: 5173,
    proxy: {
      '^/(auth|users|conversations|health|chat|judge|decks|cards)': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        bypass(req) {
          // Browser page navigations include text/html — let Vite serve index.html instead
          if (req.headers.accept?.includes('text/html')) return req.url
        },
      },
    },
  },
})
