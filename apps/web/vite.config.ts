import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  envDir: '../..', // read the repo-root .env
  envPrefix: ['VITE_', 'CLINIC_TZ'], // CLINIC_TZ is shared with the API
  server: { port: 5173, strictPort: true },
});
