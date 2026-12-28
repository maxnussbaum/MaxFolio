import { expect, test } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Shell } from './Shell'

test('no financial controls are enabled except Markets and Operations diagnostics', () => {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <Shell status="Offline" />
    </QueryClientProvider>,
  )
  const nav = screen.getByRole('navigation')
  expect(nav.querySelectorAll('button:disabled').length).toBe(10)
  expect(screen.getByRole('button', { name: /Operations/i })).toBeTruthy()
  expect(screen.getByRole('button', { name: /Markets/i })).toBeTruthy()
  expect(screen.getByText('Trading disabled')).toBeTruthy()
  fireEvent.change(screen.getByRole('combobox'), { target: { value: 'dark' } })
  expect(document.querySelector('[data-theme="dark"]')).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: /Markets/i }))
  expect(screen.getByText(/Markets, holdings & macro vintages/i)).toBeTruthy()
})

