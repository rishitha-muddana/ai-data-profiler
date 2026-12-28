import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  // The site lives at rishitha-muddana.github.io/ai-data-profiler/
  base: '/ai-data-profiler/',
  plugins: [react()],
  server: { fs: { allow: ['..'] } },
})
