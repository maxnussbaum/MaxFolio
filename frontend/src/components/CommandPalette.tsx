import * as React from 'react'
import { Command } from 'cmdk'
import { Search } from 'lucide-react'
import { filterCommands, groupCommands, type CommandItem } from '../domain/search'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from './ui'

export interface CommandPaletteProps {
  open: boolean
  onOpenChange: (open: boolean) => void
  items: readonly CommandItem[]
  onSelect: (id: string) => void
}

export function CommandPalette({
  open,
  onOpenChange,
  items,
  onSelect,
}: CommandPaletteProps) {
  const [query, setQuery] = React.useState('')

  React.useEffect(() => {
    if (!open) {
      setQuery('')
    }
  }, [open])

  const filtered = React.useMemo(() => filterCommands(items, query), [items, query])
  const grouped = React.useMemo(() => groupCommands(filtered), [filtered])

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="p-0 overflow-hidden">
        <DialogHeader className="sr-only">
          <DialogTitle>Command palette</DialogTitle>
          <DialogDescription>
            Search enabled navigation, appearance, privacy, and workspace actions.
          </DialogDescription>
        </DialogHeader>
        <Command shouldFilter={false} className="flex flex-col bg-panel text-ink">
          <div className="flex items-center gap-2 border-b border-line px-3.5 py-2.5 pr-12">
            <Search className="h-4 w-4 shrink-0 text-muted" aria-hidden="true" />
            <Command.Input
              autoFocus
              value={query}
              onValueChange={setQuery}
              placeholder="Type a command or search…"
              aria-label="Search commands"
              className="w-full bg-transparent text-sm text-ink outline-none placeholder:text-muted"
            />
          </div>
          <Command.List className="max-h-72 overflow-y-auto p-2">
            {filtered.length === 0 && (
              <div className="px-3 py-6 text-center text-sm text-muted">
                No matching commands.
              </div>
            )}
            {Object.entries(grouped).map(([group, groupItems]) => (
              <Command.Group
                key={group}
                heading={group}
                className="mb-2 last:mb-0 [&_[cmdk-group-heading]]:px-2 [&_[cmdk-group-heading]]:py-1 [&_[cmdk-group-heading]]:text-xs [&_[cmdk-group-heading]]:font-bold [&_[cmdk-group-heading]]:uppercase [&_[cmdk-group-heading]]:tracking-wider [&_[cmdk-group-heading]]:text-muted"
              >
                {groupItems?.map((item) => (
                  <Command.Item
                    key={item.id}
                    value={item.id}
                    disabled={item.disabled}
                    onSelect={() => {
                      if (!item.disabled) {
                        onSelect(item.id)
                        onOpenChange(false)
                      }
                    }}
                    className="flex cursor-pointer items-center justify-between gap-2 rounded-md px-2.5 py-2 text-sm text-ink aria-selected:bg-panel-muted data-[disabled=true]:cursor-not-allowed data-[disabled=true]:opacity-50"
                  >
                    <div className="flex flex-col">
                      <span>{item.label}</span>
                      {item.description && (
                        <span className="text-xs text-muted">{item.description}</span>
                      )}
                    </div>
                    {item.shortcut && (
                      <kbd className="rounded border border-line bg-bg px-1.5 py-0.5 text-xs text-muted">
                        {item.shortcut}
                      </kbd>
                    )}
                  </Command.Item>
                ))}
              </Command.Group>
            ))}
          </Command.List>
        </Command>
      </DialogContent>
    </Dialog>
  )
}
