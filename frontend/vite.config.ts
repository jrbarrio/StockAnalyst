import react from '@vitejs/plugin-react';
import {defineConfig} from 'vitest/config';

const app = process.env.APP_URL ?? 'http://localhost:8501';
// The API only answers at its own address, and accepts changes only from it.
const proxied = {target: app, changeOrigin: true, headers: {origin: app}};

export default defineConfig({
  plugins: [react()],
  build: {chunkSizeWarningLimit: 1500}, // Plotly, which only the pages with charts load
  server: {proxy: Object.fromEntries(['/api', '/login', '/oauth2callback', '/logout'].map(path => [path, proxied]))},
  test: {
    include: ['src/**/*.test.{ts,tsx}'],
    environment: 'jsdom',
    setupFiles: 'src/testing/setup.ts',
    env: {TZ: 'UTC'},
    coverage: {
      include: ['src/**/*.{ts,tsx}'], // also the files that no test loads
      exclude: ['src/**/*.test.{ts,tsx}', 'src/testing/**', 'src/**/*.d.ts'],
      reporter: ['text'],
      thresholds: {statements: 80, branches: 80, functions: 80, lines: 80},
    },
  },
});
