import { describe, expect, test } from 'vitest'
import { BUNDLED_STRATEGY_SCHEMA } from './configFixtures'
import {
  evaluateRiskExample,
  formatConfigValue,
  getSchemaDefaults,
  parseConfigSchemaPayload,
  parseConfigTemplatePayload,
  validateConfigValues,
} from './configSchema'

describe('configSchema', () => {
  test('validates schema and template API payloads with zod', () => {
    const schemaRes = parseConfigSchemaPayload(BUNDLED_STRATEGY_SCHEMA)
    expect(schemaRes.ok).toBe(true)

    const badSchema = parseConfigSchemaPayload({ schema_id: '' })
    expect(badSchema.ok).toBe(false)

    const badTemplate = parseConfigTemplatePayload({ template_id: 'x' })
    expect(badTemplate.ok).toBe(false)
  })

  test('extracts defaults matching every schema field', () => {
    const defaults = getSchemaDefaults(BUNDLED_STRATEGY_SCHEMA)
    expect(defaults.us_equity_pct).toBe(54)
    expect(defaults.drift_band_bps).toBe(500)
    expect(defaults.auto_rebalance_enabled).toBe(true)
    expect(defaults.tax_awareness_mode).toBe('tax_aware_soft')
    expect(defaults.watchlist_symbols).toEqual(['EQ_CORE', 'EQ_INTL', 'BOND_CORE'])
  })

  test('validates valid defaults cleanly', () => {
    const defaults = getSchemaDefaults(BUNDLED_STRATEGY_SCHEMA)
    const result = validateConfigValues(BUNDLED_STRATEGY_SCHEMA, defaults)
    expect(result.ok).toBe(true)
  })

  test('rejects out-of-range numbers, non-integer bps, short text, and invalid select options', () => {
    const defaults = getSchemaDefaults(BUNDLED_STRATEGY_SCHEMA)
    const result = validateConfigValues(BUNDLED_STRATEGY_SCHEMA, {
      ...defaults,
      strategy_label: 'ab',
      us_equity_pct: 120,
      drift_band_bps: 50.5,
      tax_awareness_mode: 'unknown_mode',
    })
    expect(result.ok).toBe(false)
    if (!result.ok) {
      expect(result.fieldErrors.strategy_label).toBeDefined()
      expect(result.fieldErrors.us_equity_pct).toBeDefined()
      expect(result.fieldErrors.drift_band_bps).toBeDefined()
      expect(result.fieldErrors.tax_awareness_mode).toBeDefined()
    }
  })

  test('validates symbol_list entries cleanly and flags invalid symbols', () => {
    const defaults = getSchemaDefaults(BUNDLED_STRATEGY_SCHEMA)
    const bad = validateConfigValues(BUNDLED_STRATEGY_SCHEMA, {
      ...defaults,
      watchlist_symbols: ['bad lower', '12345678901234567890'],
    })
    expect(bad.ok).toBe(false)
    if (!bad.ok) {
      expect(bad.fieldErrors.watchlist_symbols).toBeDefined()
    }
  })

  test('computes deterministic illustrative risk example metrics', () => {
    const example = BUNDLED_STRATEGY_SCHEMA.risk_examples[0]!
    const defaults = getSchemaDefaults(BUNDLED_STRATEGY_SCHEMA)
    const out = evaluateRiskExample(example, defaults, -20)
    // 100,000 * (54 + 36) / 100 * (-20 / 100) = -18,000
    expect(out.equityWeightPct).toBe(90)
    expect(out.impactAmount).toBeCloseTo(-18000, 2)
    expect(out.postShockValue).toBeCloseTo(82000, 2)
  })

  test('formats bps, booleans, arrays, and scalars for human-readable display', () => {
    const bpsField = BUNDLED_STRATEGY_SCHEMA.fields.find((f) => f.key === 'drift_band_bps')!
    expect(formatConfigValue(500, bpsField)).toBe('500 bps (5.00%)')

    const boolField = BUNDLED_STRATEGY_SCHEMA.fields.find((f) => f.key === 'auto_rebalance_enabled')!
    expect(formatConfigValue(true, boolField)).toBe('Enabled')
    expect(formatConfigValue(false, boolField)).toBe('Disabled')

    const listField = BUNDLED_STRATEGY_SCHEMA.fields.find((f) => f.key === 'watchlist_symbols')!
    expect(formatConfigValue(['EQ_CORE', 'BOND_CORE'], listField)).toBe('EQ_CORE, BOND_CORE')
  })

  test('fails closed when a schema field specifies a malformed regex pattern', () => {
    const schemaWithBadPattern = {
      ...BUNDLED_STRATEGY_SCHEMA,
      fields: BUNDLED_STRATEGY_SCHEMA.fields.map((f) =>
        f.key === 'strategy_label' ? { ...f, pattern: '[unclosed' } : f,
      ),
    }
    const defaults = getSchemaDefaults(schemaWithBadPattern)
    const result = validateConfigValues(schemaWithBadPattern, defaults)
    expect(result.ok).toBe(false)
    if (!result.ok) {
      expect(result.fieldErrors.strategy_label).toContain('invalid validation pattern')
    }
  })
})
