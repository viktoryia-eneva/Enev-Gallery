import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  // 5173 is the Management System, 5174 Bus Check
  server: { port: 5175, strictPort: true },
})
