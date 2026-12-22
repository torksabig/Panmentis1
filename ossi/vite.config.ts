import { defineConfig } from 'vite';
import solid from 'vite-plugin-solid';

export default defineConfig({
  base: '/app/ossi/crm/',
  plugins: [solid()],
  server: { port: 5174, proxy: { '/api': 'http://127.0.0.1:5000' } },
});
