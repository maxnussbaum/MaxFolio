export const PRIVACY_MASK_TOKEN = '••••••'
export const DEFAULT_LOCALE = 'en-US'

export interface FormatCurrencyOptions {
  currency?: string
  locale?: string
  masked?: boolean
  digits?: number
}

export interface FormatPercentOptions {
  locale?: string
  masked?: boolean
  digits?: number
}

export interface FormatNumberOptions {
  locale?: string
  masked?: boolean
  digits?: number
}

export interface FormatDateOptions {
  locale?: string
}

export function formatCurrency(
  value: number,
  options: FormatCurrencyOptions = {},
): string {
  const {
    currency = 'USD',
    locale = DEFAULT_LOCALE,
    masked = false,
    digits = 2,
  } = options
  if (masked) {
    return PRIVACY_MASK_TOKEN
  }
  if (!Number.isFinite(value)) {
    return '—'
  }
  return new Intl.NumberFormat(locale, {
    style: 'currency',
    currency,
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value)
}

export function formatPercent(
  value: number,
  options: FormatPercentOptions = {},
): string {
  const { locale = DEFAULT_LOCALE, masked = false, digits = 2 } = options
  if (masked) {
    return PRIVACY_MASK_TOKEN
  }
  if (!Number.isFinite(value)) {
    return '—'
  }
  return new Intl.NumberFormat(locale, {
    style: 'percent',
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value)
}

export function formatNumber(
  value: number,
  options: FormatNumberOptions = {},
): string {
  const { locale = DEFAULT_LOCALE, masked = false, digits = 2 } = options
  if (masked) {
    return PRIVACY_MASK_TOKEN
  }
  if (!Number.isFinite(value)) {
    return '—'
  }
  return new Intl.NumberFormat(locale, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value)
}

export function formatDate(
  isoDate: string,
  options: FormatDateOptions = {},
): string {
  const { locale = DEFAULT_LOCALE } = options
  const parts = /^(\d{4})-(\d{2})-(\d{2})$/.exec(isoDate.trim())
  let date: Date
  if (parts) {
    const year = Number(parts[1])
    const month = Number(parts[2])
    const day = Number(parts[3])
    date = new Date(Date.UTC(year, month - 1, day))
    if (
      date.getUTCFullYear() !== year ||
      date.getUTCMonth() !== month - 1 ||
      date.getUTCDate() !== day
    ) {
      return '—'
    }
  } else {
    date = new Date(isoDate)
  }
  if (Number.isNaN(date.getTime())) {
    return '—'
  }
  return new Intl.DateTimeFormat(locale, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    timeZone: 'UTC',
  }).format(date)
}
