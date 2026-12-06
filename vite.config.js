import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';
import process from 'node:process';
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  return {
    base: '/e-plant-shopping-app/',
    plugins: [
      react(),
      {
        name: 'dashboard-development-route',
        configureServer(server) {
          server.middlewares.use((request, _response, next) => {
            const [path, search] = (request.url || '').split('?');
            if (path === '/dashboard' || path === '/dashboard/') {
              request.url = `/e-plant-shopping-app/${search ? `?${search}` : ''}`;
            }
            next();
          });
        },
      },
    ],
    server: { host: '127.0.0.1', port: 5177, strictPort: true,
      proxy: { '/api': { target: env.VITE_API_PROXY_TARGET || 'http://127.0.0.1:8003', changeOrigin: true } } },
  };
});
