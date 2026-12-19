import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react-swc'
import path from 'path'

// https://vitejs.dev/config/
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const apiTarget = env.VITE_API_BASE_URL || 'http://localhost:8000'

  return {
    plugins: [react()],
    resolve: {
      alias: {
        '@': path.resolve(__dirname, './src'),
        '@workstation/shared': path.resolve(__dirname, '../../packages/shared'),
        '@workstation/ui': path.resolve(__dirname, '../../packages/ui/src'),
        '@superapp': path.resolve(__dirname, './src'),
        'react-native': 'react-native-web',
      },
    },
    server: {
      proxy: {
        '/api': {
          target: apiTarget,
          changeOrigin: true,
          ws: true,
        }
      }
    },
    build: {
      // Chunking is left to Vite/Rollup's automatic strategy ON PURPOSE.
      // A previous custom manualChunks() (separating react-vendor / vendor / charts / motion) split
      // circularly-dependent modules across chunks, which produced a load-order temporal-dead-zone at
      // runtime ("Cannot access 'X' before initialization") — the production bundle failed to mount
      // React entirely (dev was fine because it doesn't chunk). Automatic chunking orders circular deps
      // correctly. Keep the warning limit generous since the SPA is large.
      chunkSizeWarningLimit: 1600,
    },
    // W579 (FU-352) — the frontend test runner. vitest is pinned to the 3.x line DELIBERATELY (the Owner's
    // ruling of 13 Dec 2026 took vite to 6.4 and vitest to 3.2 for their advisories): vitest 4 and 5 type
    // vi.fn() and the test files' node imports differently, so tsc fails on the test files unchanged
    // (FU-2289 holds what remains). Upgrading the build to satisfy a test runner is the change most likely
    // to break the bundle (see the chunking note above for what that costs). `environment: jsdom` is what
    // makes a render real rather than a text scan.
    test: {
      environment: 'jsdom',
      globals: true,
      setupFiles: ['./vitest.setup.ts'],
      // only the rendered tests — the Python suite owns everything else, and a runner that silently
      // collected .py or e2e files would report a green nobody asked for. W977: one exception, by name:
      // src/audit/FidelityAuditFinal.test.ts drives the final audit's workflow script with planted agents. It
      // renders no page; it is here because this is the only JavaScript runner the repository's CI declares
      include: ['src/**/*.test.{ts,tsx}'],
      restoreMocks: true,
      // review 2 of G18 - the rendered pages (the Cockpit's 19 files above all) are slow renders against captured
      // answers. On a loaded machine (four busy processes beside it) VSBCockpit.actions.test.tsx failed every run with
      // its page right: a wait ran out (Testing Library's 1s, vitest.setup.ts), and its slowest files come near the 5s
      // test budget. The budgets are time only: no assertion changes, and a wait that never holds still fails.
      testTimeout: 30000,
      hookTimeout: 30000,
    },
  }
})
