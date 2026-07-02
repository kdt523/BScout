import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    host: true,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        timeout: 0,           // Never timeout — needed for SSE streams
        proxyTimeout: 0,
        ws: true,
      },
      '/static': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        timeout: 0,
      },
    },
  },
  build: {
    outDir: 'dist',
    sourcemap: false,
    rollupOptions: {
      output: {
        manualChunks: {
          'react-vendor': ['react', 'react-dom', 'react-router-dom'],
          'map-vendor': ['mapbox-gl', 'react-map-gl'],
          'chart-vendor': ['recharts'],
        },
      },
    },
  },
})
