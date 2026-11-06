import { defineConfig } from 'vite';

// The backend (FastAPI) runs on :8000. In dev, Vite proxies /api to it so the
// browser only ever talks to the Vite origin. In production, point the built
// bundle at the API with the VITE_API_BASE env var, or serve both behind one host.
export default defineConfig({
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': {
        target: process.env.VITE_API_TARGET ?? 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
  build: {
    target: 'es2022',
    outDir: 'dist',
  },
});
