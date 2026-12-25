export const MAX_SCALE = 12

export type RoundingMode =
  | 'half_even'
  | 'half_up'
  | 'toward_zero'
  | 'floor'
  | 'ceil'

export interface MoneyDTO {
  readonly amount: string
  readonly currency: string
  readonly scale: number
}

export interface QuantityDTO {
  readonly value: string
  readonly scale: number
}

const DECIMAL_RE = /^-?[0-9]+(?:\.[0-9]+)?$/
const CURRENCY_RE = /^[A-Z]{3}$/
const ALL_ZEROS_RE = /^0*$/
const LEADING_ZEROS_RE = /^0+/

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

function validateScale(input: unknown, label: string): number {
  if (
    typeof input !== 'number' ||
    !Number.isInteger(input) ||
    input < 0 ||
    input > MAX_SCALE
  ) {
    throw new Error(`${label}.scale must be an integer between 0 and ${MAX_SCALE}`)
  }
  return input
}

function validateCurrency(input: unknown): string {
  if (typeof input !== 'string' || !CURRENCY_RE.test(input)) {
    throw new Error('MoneyDTO.currency must be 3 uppercase ASCII letters')
  }
  return input
}

function canonicalizeDecimal(
  input: unknown,
  scale: number,
  label: string,
): string {
  if (typeof input !== 'string') {
    throw new Error(`${label} must be a decimal string`)
  }
  if (!DECIMAL_RE.test(input)) {
    throw new Error(`${label} has invalid decimal format: ${input}`)
  }

  const isNegative = input.startsWith('-')
  const unsigned = isNegative ? input.slice(1) : input
  const dotIndex = unsigned.indexOf('.')
  const intRaw = dotIndex === -1 ? unsigned : unsigned.slice(0, dotIndex)
  const fracRaw = dotIndex === -1 ? '' : unsigned.slice(dotIndex + 1)

  if (fracRaw.length > scale) {
    throw new Error(
      `${label} has ${fracRaw.length} fractional digits, exceeding scale ${scale}`,
    )
  }

  const intPart = intRaw.replace(LEADING_ZEROS_RE, '') || '0'
  const fracPart = fracRaw.padEnd(scale, '0')
  const isZero = intPart === '0' && ALL_ZEROS_RE.test(fracPart)
  const sign = isNegative && !isZero ? '-' : ''

  return scale === 0 ? `${sign}${intPart}` : `${sign}${intPart}.${fracPart}`
}

export function parseMoneyDTO(input: unknown): MoneyDTO {
  if (!isPlainObject(input)) {
    throw new Error('MoneyDTO must be a plain object')
  }
  assertExactKeys(input, ['amount', 'currency', 'scale'], 'MoneyDTO')

  const scale = validateScale(input['scale'], 'MoneyDTO')
  const currency = validateCurrency(input['currency'])
  const amount = canonicalizeDecimal(input['amount'], scale, 'MoneyDTO.amount')

  return { amount, currency, scale }
}

export function serializeMoneyDTO(value: MoneyDTO): string {
  const canonical = parseMoneyDTO(value)
  return JSON.stringify(canonical)
}

export function parseQuantityDTO(input: unknown): QuantityDTO {
  if (!isPlainObject(input)) {
    throw new Error('QuantityDTO must be a plain object')
  }
  assertExactKeys(input, ['value', 'scale'], 'QuantityDTO')

  const scale = validateScale(input['scale'], 'QuantityDTO')
  const value = canonicalizeDecimal(input['value'], scale, 'QuantityDTO.value')

  return { value, scale }
}

export function serializeQuantityDTO(value: QuantityDTO): string {
  const canonical = parseQuantityDTO(value)
  return JSON.stringify(canonical)
}
