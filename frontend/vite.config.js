import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  base: '/static/', // must match STATIC_URL in Django settings
  server: {
    port: 5173,
    strictPort: true, // django-vite expects the dev server on this port
  },
  build: {
    outDir: 'dist',
    assetsDir: 'react',
    manifest: 'manifest.json',
    rollupOptions: { input: 'src/main.jsx' },
  },
})
