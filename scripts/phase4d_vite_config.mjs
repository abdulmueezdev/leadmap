import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Prevent the local validation server from reading repository .env files.
export default defineConfig({
  envDir: process.env.LEADMAP_VITE_ENV_DIR,
  plugins: [react()],
});
