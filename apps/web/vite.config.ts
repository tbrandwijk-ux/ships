import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { '/api': process.env.KEEL_GEOMETRY_URL ?? 'http://localhost:8000' },
  },
  build: { chunkSizeWarningLimit: 1500 },
  test: { environment: 'node' },
});
