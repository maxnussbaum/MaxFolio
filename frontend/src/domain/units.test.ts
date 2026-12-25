import { describe, expect, it } from 'vitest'
import fixtures from '../../../tests/fixtures/decimal_roundtrip.json'
import {
  MAX_SCALE,
  parseMoneyDTO,
  parseQuantityDTO,
  serializeMoneyDTO,
  serializeQuantityDTO,
} from './units'

describe('units decimal wire boundary', () => {
  it('exposes MAX_SCALE of 12', () => {
    expect(MAX_SCALE).toBe(12)
  })

  it('round-trips all golden MoneyDTO fixtures verbatim as strings', () => {
    for (const vector of fixtures.money) {
      const parsed = parseMoneyDTO(vector.input)
      const serialized = serializeMoneyDTO(parsed)
      const decoded: unknown = JSON.parse(serialized)
      expect(decoded).toEqual(vector.canonical)
    }
  })

  it('preserves integers above Number.MAX_SAFE_INTEGER verbatim', () => {
    const raw = {
      amount: '9007199254740993.12345678',
      currency: 'USD',
      scale: 8,
    }
    const parsed = parseMoneyDTO(raw)
    expect(parsed.amount).toBe('9007199254740993.12345678')
    const serialized = serializeMoneyDTO(parsed)
    expect(serialized).toContain('"9007199254740993.12345678"')
  })

  it('round-trips all golden QuantityDTO fixtures verbatim as strings', () => {
    for (const vector of fixtures.quantity) {
      const parsed = parseQuantityDTO(vector.input)
      const serialized = serializeQuantityDTO(parsed)
      const decoded: unknown = JSON.parse(serialized)
      expect(decoded).toEqual(vector.canonical)
    }
  })

  it.each([12.34, null, true, undefined, {}])(
    'rejects non-string MoneyDTO amount: %p',
    (amount) => {
      expect(() =>
        parseMoneyDTO({ amount, currency: 'USD', scale: 2 }),
      ).toThrow()
    },
  )

  it.each(['usd', 'US', 'USDD', '12A', ''])(
    'rejects invalid currency: %p',
    (currency) => {
      expect(() =>
        parseMoneyDTO({ amount: '1.00', currency, scale: 2 }),
      ).toThrow()
    },
  )

  it.each([-1, 13, 1.5, '2', null])(
    'rejects invalid scale on MoneyDTO and QuantityDTO: %p',
    (scale) => {
      expect(() =>
        parseMoneyDTO({ amount: '1', currency: 'USD', scale }),
      ).toThrow()
      expect(() => parseQuantityDTO({ value: '1', scale })).toThrow()
    },
  )

  it('rejects excess fractional digits', () => {
    expect(() =>
      parseMoneyDTO({ amount: '1.234', currency: 'USD', scale: 2 }),
    ).toThrow()
    expect(() => parseQuantityDTO({ value: '1.23456', scale: 4 })).toThrow()
  })

  it.each(['1e-5', '+1.00', ' 1.00', '1.00 ', '1..2', '', 'abc', '.5', '5.'])(
    'rejects invalid decimal string format: %p',
    (bad) => {
      expect(() =>
        parseMoneyDTO({ amount: bad, currency: 'USD', scale: 2 }),
      ).toThrow()
      expect(() => parseQuantityDTO({ value: bad, scale: 2 })).toThrow()
    },
  )

  it('rejects extra keys on MoneyDTO and QuantityDTO', () => {
    expect(() =>
      parseMoneyDTO({ amount: '1.00', currency: 'USD', scale: 2, extra: true }),
    ).toThrow()
    expect(() =>
      parseQuantityDTO({ value: '1.00', scale: 2, extra: true }),
    ).toThrow()
  })
})
