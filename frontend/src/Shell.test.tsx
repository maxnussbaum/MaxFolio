import { afterEach, beforeEach, expect, test } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Shell } from './Shell'

beforeEach(() => {
  localStorage.clear()
})

afterEach(cleanup)

function renderShell(status = 'Offline') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <Shell status={status} />
    </QueryClientProvider>,
  )
}

test('activates Investing alongside Overview, Portfolio, Accounts, Markets, Operations and Settings', () => {
  renderShell()
  const nav = screen.getByRole('navigation', { name: 'Workspaces' })
  expect(nav.querySelectorAll('button:disabled').length).toBe(5)
  expect(screen.getByRole('button', { name: /Overview/i })).toBeTruthy()
  expect(screen.getByRole('button', { name: /02\s*Portfolio/i })).toBeTruthy()
  expect(screen.getByRole('button', { name: /Accounts/i })).toBeTruthy()
  expect(screen.getByRole('button', { name: /Investing/i })).toBeTruthy()
  expect(screen.getByRole('button', { name: /Operations/i })).toBeTruthy()
  expect(screen.getByRole('button', { name: /Markets/i })).toBeTruthy()
  expect(screen.getByRole('button', { name: /Settings/i })).toBeTruthy()
  expect(screen.getByText('Trading disabled')).toBeTruthy()

  fireEvent.change(screen.getByRole('combobox', { name: 'Appearance' }), {
    target: { value: 'dark' },
  })
  expect(document.querySelector('[data-theme="dark"]')).toBeTruthy()
  expect(document.documentElement.getAttribute('data-theme')).toBe('dark')

  fireEvent.click(screen.getByRole('button', { name: /Markets/i }))
  expect(screen.getByText(/Markets, holdings & macro vintages/i)).toBeTruthy()
  expect(screen.getByRole('navigation', { name: 'Breadcrumb' }).textContent).toContain('Markets')

  fireEvent.click(screen.getByRole('button', { name: /Investing/i }))
  expect(screen.getByRole('heading', { name: 'Investing' })).toBeTruthy()
  expect(screen.getByRole('navigation', { name: 'Breadcrumb' }).textContent).toContain('Investing')
})

test('supports density toggle, privacy masking, and keyboard command palette', () => {
  renderShell()
  expect(screen.getByText('$100,380.75')).toBeTruthy()

  // Toggle privacy mask — raw currency value must disappear from DOM text
  fireEvent.click(screen.getByRole('switch', { name: 'Privacy mask' }))
  expect(document.querySelector('[data-privacy="masked"]')).toBeTruthy()
  expect(screen.queryByText('$100,380.75')).toBeNull()
  expect(screen.getAllByLabelText('Hidden value').length).toBeGreaterThanOrEqual(1)

  // Toggle compact density
  fireEvent.click(screen.getByRole('switch', { name: 'Compact density' }))
  expect(document.querySelector('[data-density="professional"]')).toBeTruthy()
  expect(document.documentElement.getAttribute('data-density')).toBe('professional')

  // Open command palette with Ctrl+K and switch to High contrast theme
  fireEvent.keyDown(window, { key: 'k', ctrlKey: true })
  const searchInput = screen.getByPlaceholderText('Type a command or search…')
  fireEvent.change(searchInput, { target: { value: 'contrast' } })
  fireEvent.click(screen.getByText('Theme: High contrast'))
  expect(document.querySelector('[data-theme="contrast"]')).toBeTruthy()
  expect(document.documentElement.getAttribute('data-theme')).toBe('contrast')
})
