import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import type { ColumnDef } from '@tanstack/react-table'
import { afterEach, describe, expect, test } from 'vitest'
import {
  Alert,
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
  DataTable,
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
  Field,
  Input,
  NativeSelect,
  Switch,
} from './index'

afterEach(cleanup)

interface Row {
  id: string
  name: string
  amount: number
}

const COLUMNS: ColumnDef<Row, unknown>[] = [
  {
    accessorKey: 'name',
    header: 'Name',
  },
  {
    accessorKey: 'amount',
    header: 'Amount',
    meta: { align: 'right', sensitive: true, label: 'Amount (USD)' },
    cell: ({ row }) => `$${row.original.amount.toFixed(2)}`,
  },
]

const ROWS: Row[] = [
  { id: '1', name: 'Beta Fund', amount: 250.5 },
  { id: '2', name: 'Alpha Fund', amount: 100.25 },
]

describe('UI primitives', () => {
  test('renders Button variants, disabled state, and asChild slot', () => {
    render(
      <div>
        <Button variant="danger" size="sm">
          Stop
        </Button>
        <Button disabled>Disabled</Button>
        <Button asChild>
          <a href="#test">Anchor</a>
        </Button>
      </div>,
    )
    expect(screen.getByRole('button', { name: 'Stop' })).toBeTruthy()
    expect((screen.getByRole('button', { name: 'Disabled' }) as HTMLButtonElement).disabled).toBe(true)
    expect(screen.getByRole('link', { name: 'Anchor' }).getAttribute('href')).toBe('#test')
  })

  test('renders Card, Badge, and semantic Alert roles', () => {
    render(
      <Card>
        <CardHeader>
          <CardTitle>Summary</CardTitle>
          <CardDescription>Synthetic card</CardDescription>
        </CardHeader>
        <CardContent>
          <Badge variant="accent">Synthetic</Badge>
          <Alert variant="danger">Error banner</Alert>
          <Alert variant="info">Info banner</Alert>
        </CardContent>
        <CardFooter>Footer meta</CardFooter>
      </Card>,
    )
    expect(screen.getByRole('heading', { name: 'Summary' })).toBeTruthy()
    expect(screen.getByRole('alert').textContent).toBe('Error banner')
    expect(screen.getByRole('status').textContent).toBe('Info banner')
  })

  test('wires Field label, description, error, and aria attributes', () => {
    render(
      <Field id="ticker" label="Ticker" description="Use synthetic symbol" error="Required">
        <Input placeholder="SYN-US" />
      </Field>,
    )
    const input = screen.getByLabelText('Ticker')
    expect(input.getAttribute('aria-invalid')).toBe('true')
    expect(input.getAttribute('aria-describedby')).toContain('ticker-description')
    expect(input.getAttribute('aria-describedby')).toContain('ticker-error')
  })

  test('supports Switch toggle and NativeSelect', () => {
    render(
      <div>
        <Switch aria-label="Privacy mask" />
        <NativeSelect aria-label="Theme" defaultValue="light">
          <option value="light">Light</option>
          <option value="dark">Dark</option>
        </NativeSelect>
      </div>,
    )
    const toggle = screen.getByRole('switch', { name: 'Privacy mask' })
    expect(toggle.getAttribute('aria-checked')).toBe('false')
    fireEvent.click(toggle)
    expect(toggle.getAttribute('aria-checked')).toBe('true')

    const select = screen.getByRole('combobox', { name: 'Theme' }) as HTMLSelectElement
    fireEvent.change(select, { target: { value: 'dark' } })
    expect(select.value).toBe('dark')
  })

  test('supports Collapsible disclosure and Dialog open/escape close', () => {
    render(
      <div>
        <Collapsible>
          <CollapsibleTrigger asChild>
            <Button>Toggle details</Button>
          </CollapsibleTrigger>
          <CollapsibleContent>Hidden details body</CollapsibleContent>
        </Collapsible>

        <Dialog>
          <DialogTrigger asChild>
            <Button>Open dialog</Button>
          </DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Modal title</DialogTitle>
              <DialogDescription>Modal description</DialogDescription>
            </DialogHeader>
          </DialogContent>
        </Dialog>
      </div>,
    )

    fireEvent.click(screen.getByRole('button', { name: 'Toggle details' }))
    expect(screen.getByText('Hidden details body')).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: 'Open dialog' }))
    expect(screen.getByRole('dialog')).toBeTruthy()
    fireEvent.keyDown(document.activeElement ?? document.body, { key: 'Escape' })
    expect(screen.queryByRole('dialog')).toBeNull()
  })

  test('DataTable supports sorting, filtering, masking, responsive labels, empty, loading, and error states', () => {
    const { rerender } = render(
      <DataTable
        caption="Holdings fixture"
        data={ROWS}
        columns={COLUMNS}
        searchable
        searchPlaceholder="Filter funds"
      />,
    )

    const sortBtn = screen.getByRole('button', { name: /Name/i })
    fireEvent.click(sortBtn)
    const rowsAfterAsc = screen.getAllByRole('row')
    expect(rowsAfterAsc[1]?.textContent).toContain('Alpha Fund')

    fireEvent.click(sortBtn)
    const rowsAfterDesc = screen.getAllByRole('row')
    expect(rowsAfterDesc[1]?.textContent).toContain('Beta Fund')

    // Responsive card data-label attribute present
    const amountCell = screen.getByText('$250.50').closest('td')
    expect(amountCell?.getAttribute('data-label')).toBe('Amount (USD)')

    // Filtering
    fireEvent.change(screen.getByRole('searchbox', { name: 'Filter funds' }), {
      target: { value: 'Alpha' },
    })
    expect(screen.queryByText('Beta Fund')).toBeNull()
    expect(screen.getByText('Alpha Fund')).toBeTruthy()

    // Clear filter and verify privacy masking hides raw numbers from DOM text AND search
    fireEvent.change(screen.getByRole('searchbox', { name: 'Filter funds' }), {
      target: { value: '' },
    })
    rerender(
      <DataTable
        caption="Holdings fixture"
        data={ROWS}
        columns={COLUMNS}
        masked
        searchable
        searchPlaceholder="Filter funds"
      />,
    )
    expect(screen.queryByText('$250.50')).toBeNull()
    expect(screen.getAllByLabelText('Hidden value')).toHaveLength(2)

    fireEvent.change(screen.getByRole('searchbox', { name: 'Filter funds' }), {
      target: { value: '250.5' },
    })
    expect(screen.getByText('No rows to display.')).toBeTruthy()

    // Loading, empty, error states
    rerender(<DataTable caption="Holdings fixture" data={[]} columns={COLUMNS} loading />)
    expect(screen.getByText('Loading data…')).toBeTruthy()

    rerender(
      <DataTable caption="Holdings fixture" data={[]} columns={COLUMNS} emptyMessage="Nothing here" />,
    )
    expect(screen.getByText('Nothing here')).toBeTruthy()

    rerender(
      <DataTable caption="Holdings fixture" data={[]} columns={COLUMNS} error="Failed to load" />,
    )
    expect(screen.getByRole('alert').textContent).toBe('Failed to load')
  })
})
