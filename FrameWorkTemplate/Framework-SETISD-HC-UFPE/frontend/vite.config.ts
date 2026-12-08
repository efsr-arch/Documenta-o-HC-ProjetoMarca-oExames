import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import path from 'path'
import { fileURLToPath } from 'url'
import tailwindcss from '@tailwindcss/vite'

const __dirname = path.dirname(fileURLToPath(import.meta.url))

// https://vitejs.dev/config/
const devEnvDir = process.env.SIGEX_DEV_ENV_DIR

export default defineConfig(({ command }) => ({
  base: '/',
  envDir: command === 'serve' ? devEnvDir : undefined,
  cacheDir: command === 'serve' && devEnvDir ? path.join(devEnvDir, 'cache') : undefined,
  plugins: [vue(), tailwindcss()],
  build: {
    outDir: path.resolve(__dirname, '../src/static/dist'),
    emptyOutDir: true,
  },
  server: {
    proxy: {
      ...(process.env.SIGEX_DEMO_PROXY_TOKEN && {
        '^/api/acompanhamento(?:/|$)': {
          target: process.env.SIGEX_DEV_BACKEND_URL || 'http://127.0.0.1:8000',
          changeOrigin: true,
          configure: proxy => proxy.on('proxyReq', request => {
            request.setHeader('X-Sigex-Demo-Proxy', process.env.SIGEX_DEMO_PROXY_TOKEN!);
          }),
        },
      }),
      '/api': {
        target: (command === 'serve' && process.env.SIGEX_DEV_BACKEND_URL) || 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    }
  }
}))
