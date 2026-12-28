import { describe, expect, test } from 'vitest'
import { filterCommands, groupCommands, type CommandItem } from './search'

const SAMPLE_COMMANDS: readonly CommandItem[] = [
  { id: 'nav-overview', label: 'Go to Overview', group: 'Navigation', keywords: ['home', 'summary'], disabled: false },
  { id: 'nav-markets', label: 'Go to Markets', group: 'Navigation', keywords: ['prices', 'macro'], disabled: false },
  { id: 'nav-risk', label: 'Risk (planned)', group: 'Navigation', keywords: ['var'], disabled: true },
  { id: 'theme-dark', label: 'Switch to Dark theme', group: 'Appearance', keywords: ['color'], disabled: false },
  { id: 'privacy-toggle', label: 'Toggle Privacy Mask', group: 'Privacy', keywords: ['hide', 'redact'], disabled: false },
]

describe('command search', () => {
  test('returns all items when query is empty or whitespace', () => {
    expect(filterCommands(SAMPLE_COMMANDS, '   ')).toHaveLength(SAMPLE_COMMANDS.length)
  })

  test('matches labels, groups, and keywords case-insensitively', () => {
    expect(filterCommands(SAMPLE_COMMANDS, 'macro').map((c) => c.id)).toEqual(['nav-markets'])
    expect(filterCommands(SAMPLE_COMMANDS, 'PRIVACY').map((c) => c.id)).toEqual(['privacy-toggle'])
    expect(filterCommands(SAMPLE_COMMANDS, 'dark').map((c) => c.id)).toEqual(['theme-dark'])
  })

  test('preserves disabled flag honestly on planned items', () => {
    const matches = filterCommands(SAMPLE_COMMANDS, 'risk')
    expect(matches).toHaveLength(1)
    expect(matches[0]?.disabled).toBe(true)
  })

  test('groups commands by category preserving order', () => {
    const grouped = groupCommands(SAMPLE_COMMANDS)
    expect(Object.keys(grouped)).toEqual(['Navigation', 'Appearance', 'Privacy'])
    expect(grouped.Navigation).toHaveLength(3)
  })
})
