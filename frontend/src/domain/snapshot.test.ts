import { describe, expect, it } from 'vitest'
import fixtures from '../../../tests/fixtures/portfolio_snapshot.json'
import {
  parsePortfolioSnapshotDTO,
  parseWeightDTO,
  validateAllocationGroupDTO,
} from './snapshot'

describe('portfolio snapshot wire boundary', () => {
  it('canonicalizes all valid weight fixtures', () => {
    for (const vector of fixtures.valid_weights) {
      const parsed = parseWeightDTO({
        value: vector.raw,
        scale: vector.scale,
      })
      expect(parsed.value).toBe(vector.canonical)
      expect(parsed.scale).toBe(vector.scale)
    }
  })

  it('rejects all invalid weight fixtures', () => {
    for (const vector of fixtures.invalid_weights) {
      expect(() =>
        parseWeightDTO({ value: vector.raw, scale: vector.scale }),
      ).toThrow(Error)
    }
  })

  it('accepts all valid allocation group fixtures', () => {
    for (const group of fixtures.valid_weight_groups) {
      const parsed = validateAllocationGroupDTO({
        parent_id: group.parent_id,
        entries: group.entries,
      })
      expect(parsed.parent_id).toBe(group.parent_id)
      expect(parsed.entries).toHaveLength(group.entries.length)
    }
  })

  it('rejects all invalid allocation group fixtures', () => {
    for (const group of fixtures.invalid_weight_groups) {
      expect(() =>
        validateAllocationGroupDTO({
          parent_id: group.parent_id,
          entries: group.entries,
        }),
      ).toThrow(Error)
    }
  })

  it('parses all valid portfolio snapshot fixtures', () => {
    for (const vector of fixtures.valid_snapshots) {
      const parsed = parsePortfolioSnapshotDTO({
        snapshot_id: vector.snapshot_id,
        base_currency: vector.base_currency,
        clocks: vector.clocks,
        sign_policy: vector.sign_policy,
        accounts: vector.accounts,
        allocation_groups: vector.allocation_groups,
        evidence: vector.evidence,
      })
      expect(parsed.snapshot_id).toBe(vector.snapshot_id)
      expect(parsed.base_currency).toBe(vector.base_currency)
      expect(parsed.sign_policy).toBe(vector.sign_policy)
      expect(parsed.evidence).toHaveLength(vector.expected_evidence_count)
    }
  })

  it('rejects all invalid portfolio snapshot fixtures', () => {
    for (const vector of fixtures.invalid_snapshots) {
      expect(() => parsePortfolioSnapshotDTO(vector.snapshot)).toThrow(Error)
    }
  })
})
