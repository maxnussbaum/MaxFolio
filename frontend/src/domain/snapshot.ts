import { parseStrictUtcTimestamp, validateDomainId } from './clocks'
import {
  MAX_SCALE,
  parseMoneyDTO,
  parseQuantityDTO,
  type MoneyDTO,
  type QuantityDTO,
} from './units'

export type SignPolicy = 'long_only' | 'allow_signed'

export interface WeightDTO {
  readonly value: string
  readonly scale: number
}

export interface AllocationEntryDTO {
  readonly child_id: string
  readonly weight: string
  readonly scale: number
}

export interface AllocationGroupDTO {
  readonly parent_id: string
  readonly entries: readonly AllocationEntryDTO[]
}

export interface PositionDTO {
  readonly instrument_id: string
  readonly quantity: QuantityDTO
  readonly market_value: MoneyDTO
}

export interface AccountSnapshotDTO {
  readonly account_id: string
  readonly cash: MoneyDTO
  readonly positions: readonly PositionDTO[]
}

export interface EvidenceRefDTO {
  readonly event_id: string
  readonly observation_id: string | null
  readonly stamp: {
    readonly effective_at: string
    readonly known_at: string
  }
}

export interface PortfolioSnapshotDTO {
  readonly snapshot_id: string
  readonly base_currency: string
  readonly clocks: {
    readonly event_time: string
    readonly availability_time: string
    readonly processing_time: string
  }
  readonly sign_policy: SignPolicy
  readonly accounts: readonly AccountSnapshotDTO[]
  readonly allocation_groups: readonly AllocationGroupDTO[]
  readonly evidence: readonly EvidenceRefDTO[]
}

const CURRENCY_RE = /^[A-Z]{3}$/
const TEN = 10n

function isPlainObject(input: unknown): input is Record<string, unknown> {
  if (typeof input !== 'object' || input === null || Array.isArray(input)) {
    return false
  }
  const proto: unknown = Object.getPrototypeOf(input)
  return proto === Object.prototype || proto === null
}

function assertExactKeys(
  record: Record<string, unknown>,
  expected: readonly string[],
  label: string,
): void {
  const keys = Object.keys(record)
  if (keys.length !== expected.length) {
    throw new Error(`${label} has invalid keys`)
  }
  for (const key of expected) {
    if (!Object.prototype.hasOwnProperty.call(record, key)) {
      throw new Error(`${label} is missing required key: ${key}`)
    }
  }
}

function validateCurrencyCode(input: unknown, label: string): string {
  if (typeof input !== 'string' || !CURRENCY_RE.test(input)) {
    throw new Error(`${label} must be 3 uppercase ASCII letters`)
  }
  return input
}

function validateTimestampField(input: unknown, label: string): string {
  if (typeof input !== 'string') {
    throw new Error(`${label} must be a string`)
  }
  return parseStrictUtcTimestamp(input)
}

function validateDomainIdField(input: unknown, label: string): string {
  if (typeof input !== 'string') {
    throw new Error(`${label} must be a string`)
  }
  return validateDomainId(input)
}

function scaledUnit(scale: number): bigint {
  if (!Number.isInteger(scale) || scale < 0 || scale > MAX_SCALE) {
    throw new Error(`scale must be an integer between 0 and ${MAX_SCALE}`)
  }
  return TEN ** BigInt(scale)
}

function canonicalDecimalToScaledBigInt(value: string, scale: number): bigint {
  const negative = value.startsWith('-')
  const unsigned = negative ? value.slice(1) : value
  const dotIndex = unsigned.indexOf('.')
  const intPart = dotIndex === -1 ? unsigned : unsigned.slice(0, dotIndex)
  const fracPart = dotIndex === -1 ? '' : unsigned.slice(dotIndex + 1)
  if (fracPart.length !== scale) {
    throw new Error(
      `Canonical decimal fractional length ${fracPart.length} does not match scale ${scale}`,
    )
  }
  const digits = `${intPart}${fracPart}`
  const magnitude = BigInt(digits)
  return negative && magnitude !== 0n ? -magnitude : magnitude
}

function splitCanonicalUtcTimestamp(canonical: string): {
  readonly secondPrefix: string
  readonly nanos: string
} {
  const withoutZ = canonical.slice(0, -1)
  const dotIndex = withoutZ.indexOf('.')
  if (dotIndex === -1) {
    return { secondPrefix: withoutZ, nanos: '000000000' }
  }
  return {
    secondPrefix: withoutZ.slice(0, dotIndex),
    nanos: withoutZ.slice(dotIndex + 1).padEnd(9, '0'),
  }
}

function compareCanonicalUtcTimestamps(left: string, right: string): number {
  const a = splitCanonicalUtcTimestamp(left)
  const b = splitCanonicalUtcTimestamp(right)
  if (a.secondPrefix < b.secondPrefix) {
    return -1
  }
  if (a.secondPrefix > b.secondPrefix) {
    return 1
  }
  if (a.nanos < b.nanos) {
    return -1
  }
  if (a.nanos > b.nanos) {
    return 1
  }
  return 0
}

export function parseWeightDTO(input: unknown): WeightDTO {
  const canonical = parseQuantityDTO(input)
  const scaled = canonicalDecimalToScaledBigInt(canonical.value, canonical.scale)
  const one = scaledUnit(canonical.scale)
  if (scaled < 0n || scaled > one) {
    throw new Error(`WeightDTO.value must be in [0, 1]: ${canonical.value}`)
  }
  return { value: canonical.value, scale: canonical.scale }
}

export function validateAllocationGroupDTO(input: unknown): AllocationGroupDTO {
  if (!isPlainObject(input)) {
    throw new Error('AllocationGroupDTO must be a plain object')
  }
  assertExactKeys(input, ['parent_id', 'entries'], 'AllocationGroupDTO')

  const parent_id = validateDomainIdField(
    input['parent_id'],
    'AllocationGroupDTO.parent_id',
  )
  const rawEntries = input['entries']
  if (!Array.isArray(rawEntries) || rawEntries.length === 0) {
    throw new Error('AllocationGroupDTO.entries must be a non-empty array')
  }

  const seenChildren = new Set<string>()
  const entries: AllocationEntryDTO[] = []
  let groupScale: number | null = null
  let sum = 0n

  for (const rawEntry of rawEntries) {
    if (!isPlainObject(rawEntry)) {
      throw new Error('AllocationEntryDTO must be a plain object')
    }
    assertExactKeys(
      rawEntry,
      ['child_id', 'weight', 'scale'],
      'AllocationEntryDTO',
    )

    const child_id = validateDomainIdField(
      rawEntry['child_id'],
      'AllocationEntryDTO.child_id',
    )
    if (seenChildren.has(child_id)) {
      throw new Error(`Duplicate child_id in allocation group: ${child_id}`)
    }
    seenChildren.add(child_id)

    const weight = parseWeightDTO({
      value: rawEntry['weight'],
      scale: rawEntry['scale'],
    })

    if (groupScale === null) {
      groupScale = weight.scale
    } else if (weight.scale !== groupScale) {
      throw new Error(
        `Allocation group entries must share identical scale (expected ${groupScale}, got ${weight.scale})`,
      )
    }

    sum += canonicalDecimalToScaledBigInt(weight.value, weight.scale)
    entries.push({ child_id, weight: weight.value, scale: weight.scale })
  }

  if (groupScale === null) {
    throw new Error('AllocationGroupDTO.entries must be a non-empty array')
  }
  const one = scaledUnit(groupScale)
  if (sum !== one) {
    throw new Error(
      `Allocation group weights must sum exactly to 1 at scale ${groupScale}`,
    )
  }

  return { parent_id, entries }
}

function parseSignPolicy(input: unknown): SignPolicy {
  if (input === 'long_only' || input === 'allow_signed') {
    return input
  }
  throw new Error(
    `PortfolioSnapshotDTO.sign_policy must be "long_only" or "allow_signed"`,
  )
}

function parseEvidenceRefDTO(input: unknown): EvidenceRefDTO {
  if (!isPlainObject(input)) {
    throw new Error('EvidenceRefDTO must be a plain object')
  }
  assertExactKeys(
    input,
    ['event_id', 'observation_id', 'stamp'],
    'EvidenceRefDTO',
  )

  const event_id = validateDomainIdField(
    input['event_id'],
    'EvidenceRefDTO.event_id',
  )
  const rawObservationId = input['observation_id']
  const observation_id =
    rawObservationId === null
      ? null
      : validateDomainIdField(rawObservationId, 'EvidenceRefDTO.observation_id')

  const rawStamp = input['stamp']
  if (!isPlainObject(rawStamp)) {
    throw new Error('EvidenceRefDTO.stamp must be a plain object')
  }
  assertExactKeys(
    rawStamp,
    ['effective_at', 'known_at'],
    'EvidenceRefDTO.stamp',
  )

  const effective_at = validateTimestampField(
    rawStamp['effective_at'],
    'EvidenceRefDTO.stamp.effective_at',
  )
  const known_at = validateTimestampField(
    rawStamp['known_at'],
    'EvidenceRefDTO.stamp.known_at',
  )

  return {
    event_id,
    observation_id,
    stamp: { effective_at, known_at },
  }
}

function evidenceEqual(left: EvidenceRefDTO, right: EvidenceRefDTO): boolean {
  return (
    left.event_id === right.event_id &&
    left.observation_id === right.observation_id &&
    left.stamp.effective_at === right.stamp.effective_at &&
    left.stamp.known_at === right.stamp.known_at
  )
}

export function parsePortfolioSnapshotDTO(
  input: unknown,
): PortfolioSnapshotDTO {
  if (!isPlainObject(input)) {
    throw new Error('PortfolioSnapshotDTO must be a plain object')
  }
  assertExactKeys(
    input,
    [
      'snapshot_id',
      'base_currency',
      'clocks',
      'sign_policy',
      'accounts',
      'allocation_groups',
      'evidence',
    ],
    'PortfolioSnapshotDTO',
  )

  const snapshot_id = validateDomainIdField(
    input['snapshot_id'],
    'PortfolioSnapshotDTO.snapshot_id',
  )
  const base_currency = validateCurrencyCode(
    input['base_currency'],
    'PortfolioSnapshotDTO.base_currency',
  )

  const rawClocks = input['clocks']
  if (!isPlainObject(rawClocks)) {
    throw new Error('PortfolioSnapshotDTO.clocks must be a plain object')
  }
  assertExactKeys(
    rawClocks,
    ['event_time', 'availability_time', 'processing_time'],
    'PortfolioSnapshotDTO.clocks',
  )
  const clocks = {
    event_time: validateTimestampField(
      rawClocks['event_time'],
      'PortfolioSnapshotDTO.clocks.event_time',
    ),
    availability_time: validateTimestampField(
      rawClocks['availability_time'],
      'PortfolioSnapshotDTO.clocks.availability_time',
    ),
    processing_time: validateTimestampField(
      rawClocks['processing_time'],
      'PortfolioSnapshotDTO.clocks.processing_time',
    ),
  }

  const sign_policy = parseSignPolicy(input['sign_policy'])

  const rawAccounts = input['accounts']
  if (!Array.isArray(rawAccounts)) {
    throw new Error('PortfolioSnapshotDTO.accounts must be an array')
  }
  const seenAccountIds = new Set<string>()
  const accounts: AccountSnapshotDTO[] = []

  for (const rawAccount of rawAccounts) {
    if (!isPlainObject(rawAccount)) {
      throw new Error('AccountSnapshotDTO must be a plain object')
    }
    assertExactKeys(
      rawAccount,
      ['account_id', 'cash', 'positions'],
      'AccountSnapshotDTO',
    )

    const account_id = validateDomainIdField(
      rawAccount['account_id'],
      'AccountSnapshotDTO.account_id',
    )
    if (seenAccountIds.has(account_id)) {
      throw new Error(`Duplicate account_id in snapshot: ${account_id}`)
    }
    seenAccountIds.add(account_id)

    const cash = parseMoneyDTO(rawAccount['cash'])
    if (cash.currency !== base_currency) {
      throw new Error(
        `Account ${account_id} cash currency ${cash.currency} does not match base_currency ${base_currency}`,
      )
    }
    if (sign_policy === 'long_only' && cash.amount.startsWith('-')) {
      throw new Error(
        `Account ${account_id} has negative cash ${cash.amount} under long_only policy`,
      )
    }

    const rawPositions = rawAccount['positions']
    if (!Array.isArray(rawPositions)) {
      throw new Error(
        `Account ${account_id} positions must be an array`,
      )
    }
    const seenInstruments = new Set<string>()
    const positions: PositionDTO[] = []

    for (const rawPosition of rawPositions) {
      if (!isPlainObject(rawPosition)) {
        throw new Error('PositionDTO must be a plain object')
      }
      assertExactKeys(
        rawPosition,
        ['instrument_id', 'quantity', 'market_value'],
        'PositionDTO',
      )

      const instrument_id = validateDomainIdField(
        rawPosition['instrument_id'],
        'PositionDTO.instrument_id',
      )
      if (seenInstruments.has(instrument_id)) {
        throw new Error(
          `Duplicate instrument_id ${instrument_id} in account ${account_id}`,
        )
      }
      seenInstruments.add(instrument_id)

      const quantity = parseQuantityDTO(rawPosition['quantity'])
      if (sign_policy === 'long_only' && quantity.value.startsWith('-')) {
        throw new Error(
          `Position ${instrument_id} in account ${account_id} has negative quantity ${quantity.value} under long_only policy`,
        )
      }

      const market_value = parseMoneyDTO(rawPosition['market_value'])
      if (market_value.currency !== base_currency) {
        throw new Error(
          `Position ${instrument_id} in account ${account_id} market_value currency ${market_value.currency} does not match base_currency ${base_currency}`,
        )
      }

      positions.push({ instrument_id, quantity, market_value })
    }

    accounts.push({ account_id, cash, positions })
  }

  const rawGroups = input['allocation_groups']
  if (!Array.isArray(rawGroups)) {
    throw new Error('PortfolioSnapshotDTO.allocation_groups must be an array')
  }
  const seenParentIds = new Set<string>()
  const allocation_groups: AllocationGroupDTO[] = []

  for (const rawGroup of rawGroups) {
    const group = validateAllocationGroupDTO(rawGroup)
    if (seenParentIds.has(group.parent_id)) {
      throw new Error(
        `Duplicate allocation group parent_id in snapshot: ${group.parent_id}`,
      )
    }
    seenParentIds.add(group.parent_id)
    allocation_groups.push(group)
  }

  const rawEvidence = input['evidence']
  if (!Array.isArray(rawEvidence)) {
    throw new Error('PortfolioSnapshotDTO.evidence must be an array')
  }
  const evidenceByEventId = new Map<string, EvidenceRefDTO>()
  const evidence: EvidenceRefDTO[] = []

  for (const rawRef of rawEvidence) {
    const ref = parseEvidenceRefDTO(rawRef)
    if (
      compareCanonicalUtcTimestamps(
        ref.stamp.known_at,
        clocks.availability_time,
      ) > 0
    ) {
      throw new Error(
        `Evidence ${ref.event_id} known_at ${ref.stamp.known_at} is after availability_time ${clocks.availability_time}`,
      )
    }

    const existing = evidenceByEventId.get(ref.event_id)
    if (existing !== undefined) {
      if (!evidenceEqual(existing, ref)) {
        throw new Error(
          `Conflicting duplicate evidence for event_id: ${ref.event_id}`,
        )
      }
      continue
    }

    evidenceByEventId.set(ref.event_id, ref)
    evidence.push(ref)
  }

  return {
    snapshot_id,
    base_currency,
    clocks,
    sign_policy,
    accounts,
    allocation_groups,
    evidence,
  }
}
