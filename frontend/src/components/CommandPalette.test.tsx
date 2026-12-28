import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, test, vi } from 'vitest'
import { CommandPalette } from './CommandPalette'
import type { CommandItem } from '../domain/search'

afterEach(cleanup)

const ITEMS: readonly CommandItem[] = [
  {
    id: 'nav-overview',
    label: 'Go to Overview',
    group: 'Navigation',
    keywords: ['home'],
    disabled: false,
    shortcut: 'G O',
  },
  {
    id: 'nav-risk',
    label: 'Risk (planned)',
    group: 'Navigation',
    keywords: ['var'],
    disabled: true,
    description: 'Not yet enabled',
  },
]

describe('CommandPalette', () => {
  test('filters items, shows empty state, ignores disabled items, and closes on select', () => {
    const onOpenChange = vi.fn()
    const onSelect = vi.fn()

    render(
      <CommandPalette
        open
        onOpenChange={onOpenChange}
        items={ITEMS}
        onSelect={onSelect}
      />,
    )

    const input = screen.getByPlaceholderText('Type a command or search…')
    fireEvent.change(input, { target: { value: 'zzzz' } })
    expect(screen.getByText('No matching commands.')).toBeTruthy()

    fireEvent.change(input, { target: { value: 'risk' } })
    fireEvent.click(screen.getByText('Risk (planned)'))
    expect(onSelect).not.toHaveBeenCalled()

    fireEvent.change(input, { target: { value: 'overview' } })
    fireEvent.click(screen.getByText('Go to Overview'))
    expect(onSelect).toHaveBeenCalledWith('nav-overview')
    expect(onOpenChange).toHaveBeenCalledWith(false)
  })
})
