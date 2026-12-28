import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, test } from 'vitest'

const REQUIRED_THEME_TOKENS = [
  '--bg',
  '--panel',
  '--panel-muted',
  '--ink',
  '--muted',
  '--line',
  '--accent',
  '--accent-ink',
  '--danger',
  '--danger-bg',
  '--warn',
  '--focus-ring',
] as const

function extractTokens(css: string, blockPattern: RegExp): Set<string> {
  const match = css.match(blockPattern)
  if (!match?.[1]) {
    throw new Error(`Missing CSS block for pattern ${blockPattern}`)
  }
  const tokens = new Set<string>()
  for (const tokenMatch of match[1].matchAll(/(--[a-z0-9-]+)\s*:/gi)) {
    if (tokenMatch[1]) {
      tokens.add(tokenMatch[1])
    }
  }
  return tokens
}

describe('design tokens parity (Q529)', () => {
  const tokensPath = resolve(process.cwd(), 'src/styles/tokens.css')

  test('defines identical required tokens across light, dark, system-dark, and contrast themes', () => {
    const css = readFileSync(tokensPath, 'utf8')
    const blocks = [
      { name: 'root/light', pattern: /:root\s*,\s*\[data-theme=["']?light["']?\]\s*\{([^}]+)\}/ },
      { name: 'dark', pattern: /\[data-theme=["']?dark["']?\]\s*\{([^}]+)\}/ },
      {
        name: 'system-dark',
        pattern: /@media\s*\(prefers-color-scheme:\s*dark\)\s*\{\s*\[data-theme=["']?system["']?\]\s*\{([^}]+)\}\s*\}/,
      },
      { name: 'contrast', pattern: /\[data-theme=["']?contrast["']?\]\s*\{([^}]+)\}/ },
    ]

    for (const block of blocks) {
      const defined = extractTokens(css, block.pattern)
      for (const required of REQUIRED_THEME_TOKENS) {
        expect(defined.has(required), `${block.name} missing ${required}`).toBe(true)
      }
    }
  })

  test('defines consumer and professional density tokens', () => {
    const css = readFileSync(tokensPath, 'utf8')
    const consumer = extractTokens(css, /\[data-density=["']?consumer["']?\]\s*\{([^}]+)\}/)
    const professional = extractTokens(css, /\[data-density=["']?professional["']?\]\s*\{([^}]+)\}/)
    for (const token of ['--space-cell-x', '--space-cell-y', '--space-card', '--font-size-base']) {
      expect(consumer.has(token), `consumer missing ${token}`).toBe(true)
      expect(professional.has(token), `professional missing ${token}`).toBe(true)
    }
  })
})
