import { defineConfig } from 'orval'
export default defineConfig({
  maxfolio: {
    input: './openapi.json',
    output: {
      target: './src/generated/api.ts',
      client: 'react-query',
      httpClient: 'fetch',
      clean: true,
      override: { header: false },
    },
  },
})
