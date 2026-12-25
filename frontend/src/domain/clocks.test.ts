import { describe, expect, it } from 'vitest'
import fixtures from '../../../tests/fixtures/clocks_and_ids.json'
import {
  deduplicateStable,
  parseStrictUtcTimestamp,
  validateDomainId,
} from './clocks'

describe('clocks and domain identities', () => {
  it('canonicalizes all valid UTC timestamp fixtures', () => {
    for (const vector of fixtures.valid_timestamps) {
      expect(parseStrictUtcTimestamp(vector.input)).toBe(vector.canonical_utc)
    }
  })

  it('rejects all invalid timestamp fixtures', () => {
    for (const vector of fixtures.invalid_timestamps) {
      expect(() => parseStrictUtcTimestamp(vector.input)).toThrow(Error)
    }
  })

  it('accepts all valid domain ID fixtures', () => {
    for (const id of fixtures.valid_ids) {
      expect(validateDomainId(id)).toBe(id)
    }
  })

  it('rejects all invalid domain ID fixtures', () => {
    for (const badId of fixtures.invalid_ids) {
      expect(() => validateDomainId(badId)).toThrow(Error)
    }
  })

  it('deduplicates IDs while preserving first-seen order', () => {
    for (const testCase of fixtures.dedup_cases) {
      const inputIds = testCase.input.map((pair) => pair[0] ?? '')
      const expectedIds = testCase.expected.map((pair) => pair[0] ?? '')
      expect(deduplicateStable(inputIds)).toEqual(expectedIds)
    }
  })

  it('rejects invalid IDs during deduplication', () => {
    for (const badId of fixtures.invalid_ids) {
      expect(() => deduplicateStable([badId])).toThrow(Error)
    }
  })
})
