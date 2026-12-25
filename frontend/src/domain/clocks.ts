const RFC3339_RE =
  /^([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})(?:\.([0-9]{1,9}))?(Z|([+-])([0-9]{2}):([0-9]{2}))$/
const DOMAIN_ID_RE = /^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$/
const TRAILING_ZEROS_RE = /0+$/
const SECONDS_PER_DAY = 86400
const SECONDS_PER_HOUR = 3600
const SECONDS_PER_MINUTE = 60
const EPOCH_SHIFT_DAYS = 719468
const MIN_YEAR = 1
const MAX_YEAR = 9999

function isLeapYear(year: number): boolean {
  return (year % 4 === 0 && year % 100 !== 0) || year % 400 === 0
}

function daysInMonth(year: number, month: number): number {
  switch (month) {
    case 1:
    case 3:
    case 5:
    case 7:
    case 8:
    case 10:
    case 12:
      return 31
    case 4:
    case 6:
    case 9:
    case 11:
      return 30
    case 2:
      return isLeapYear(year) ? 29 : 28
    default:
      return 0
  }
}

function daysFromCivil(year: number, month: number, day: number): number {
  const adjustedYear = month <= 2 ? year - 1 : year
  const era = Math.floor(adjustedYear / 400)
  const yearOfEra = adjustedYear - era * 400
  const adjustedMonth = month > 2 ? month - 3 : month + 9
  const dayOfYear = Math.floor((153 * adjustedMonth + 2) / 5) + day - 1
  const dayOfEra =
    yearOfEra * 365 +
    Math.floor(yearOfEra / 4) -
    Math.floor(yearOfEra / 100) +
    dayOfYear
  return era * 146097 + dayOfEra - EPOCH_SHIFT_DAYS
}

function civilFromDays(days: number): {
  readonly year: number
  readonly month: number
  readonly day: number
} {
  const shifted = days + EPOCH_SHIFT_DAYS
  const era = Math.floor(shifted / 146097)
  const dayOfEra = shifted - era * 146097
  const yearOfEra = Math.floor(
    (dayOfEra -
      Math.floor(dayOfEra / 1460) +
      Math.floor(dayOfEra / 36524) -
      Math.floor(dayOfEra / 146096)) /
      365,
  )
  const rawYear = yearOfEra + era * 400
  const dayOfYear =
    dayOfEra -
    (365 * yearOfEra + Math.floor(yearOfEra / 4) - Math.floor(yearOfEra / 100))
  const mp = Math.floor((5 * dayOfYear + 2) / 153)
  const day = dayOfYear - Math.floor((153 * mp + 2) / 5) + 1
  const month = mp < 10 ? mp + 3 : mp - 9
  const year = month <= 2 ? rawYear + 1 : rawYear
  return { year, month, day }
}

function pad2(value: number): string {
  return String(value).padStart(2, '0')
}

function pad4(value: number): string {
  return String(value).padStart(4, '0')
}

export function parseStrictUtcTimestamp(raw: string): string {
  if (typeof raw !== 'string') {
    throw new Error('Timestamp must be a string')
  }

  const match = RFC3339_RE.exec(raw)
  if (match === null) {
    throw new Error(`Invalid RFC 3339 UTC timestamp: ${raw}`)
  }

  const year = Number(match[1])
  const month = Number(match[2])
  const day = Number(match[3])
  const hour = Number(match[4])
  const minute = Number(match[5])
  const second = Number(match[6])
  const fracRaw = match[7] ?? ''
  const tz = match[8]
  const offsetSign = match[9]
  const offsetHourRaw = match[10]
  const offsetMinuteRaw = match[11]

  if (year < MIN_YEAR || year > MAX_YEAR) {
    throw new Error(`Timestamp year out of range (${MIN_YEAR}..${MAX_YEAR}): ${raw}`)
  }
  if (month < 1 || month > 12) {
    throw new Error(`Timestamp month out of range (1..12): ${raw}`)
  }
  const maxDay = daysInMonth(year, month)
  if (day < 1 || day > maxDay) {
    throw new Error(`Timestamp day out of range for ${year}-${pad2(month)}: ${raw}`)
  }
  if (hour < 0 || hour > 23) {
    throw new Error(`Timestamp hour out of range (0..23): ${raw}`)
  }
  if (minute < 0 || minute > 59) {
    throw new Error(`Timestamp minute out of range (0..59): ${raw}`)
  }
  if (second < 0 || second > 59) {
    throw new Error(`Timestamp second out of range (0..59): ${raw}`)
  }

  let offsetSeconds = 0
  if (tz !== 'Z') {
    const offsetHour = Number(offsetHourRaw)
    const offsetMinute = Number(offsetMinuteRaw)
    if (offsetHour < 0 || offsetHour > 23) {
      throw new Error(`Timestamp offset hour out of range (0..23): ${raw}`)
    }
    if (offsetMinute < 0 || offsetMinute > 59) {
      throw new Error(`Timestamp offset minute out of range (0..59): ${raw}`)
    }
    if (offsetSign === '-' && offsetHour === 0 && offsetMinute === 0) {
      throw new Error(`Timestamp unknown local offset (-00:00) is rejected: ${raw}`)
    }
    const magnitude =
      offsetHour * SECONDS_PER_HOUR + offsetMinute * SECONDS_PER_MINUTE
    offsetSeconds = offsetSign === '+' ? magnitude : -magnitude
  }

  const totalSeconds =
    daysFromCivil(year, month, day) * SECONDS_PER_DAY +
    hour * SECONDS_PER_HOUR +
    minute * SECONDS_PER_MINUTE +
    second
  const utcSeconds = totalSeconds - offsetSeconds
  const utcDays = Math.floor(utcSeconds / SECONDS_PER_DAY)
  const secOfDay = utcSeconds - utcDays * SECONDS_PER_DAY

  const utcDate = civilFromDays(utcDays)
  if (utcDate.year < MIN_YEAR || utcDate.year > MAX_YEAR) {
    throw new Error(
      `Normalized UTC timestamp year out of range (${MIN_YEAR}..${MAX_YEAR}): ${raw}`,
    )
  }

  const utcHour = Math.floor(secOfDay / SECONDS_PER_HOUR)
  const utcMinute = Math.floor((secOfDay % SECONDS_PER_HOUR) / SECONDS_PER_MINUTE)
  const utcSecond = secOfDay % SECONDS_PER_MINUTE
  const fracTrimmed = fracRaw.replace(TRAILING_ZEROS_RE, '')
  const fracSuffix = fracTrimmed.length > 0 ? `.${fracTrimmed}` : ''

  return `${pad4(utcDate.year)}-${pad2(utcDate.month)}-${pad2(utcDate.day)}T${pad2(utcHour)}:${pad2(utcMinute)}:${pad2(utcSecond)}${fracSuffix}Z`
}

export function validateDomainId(raw: string): string {
  if (typeof raw !== 'string' || !DOMAIN_ID_RE.test(raw)) {
    throw new Error(`Invalid domain identifier: ${String(raw)}`)
  }
  return raw
}

export function deduplicateStable(ids: readonly string[]): string[] {
  const seen = new Set<string>()
  const result: string[] = []
  for (const id of ids) {
    const valid = validateDomainId(id)
    if (!seen.has(valid)) {
      seen.add(valid)
      result.push(valid)
    }
  }
  return result
}
