export type CommandGroup = 'Navigation' | 'Appearance' | 'Privacy' | 'Actions'

export interface CommandItem {
  id: string
  label: string
  group: CommandGroup
  keywords: readonly string[]
  disabled: boolean
  shortcut?: string
  description?: string
}

export function filterCommands(
  items: readonly CommandItem[],
  query: string,
): CommandItem[] {
  const normalized = query.trim().toLowerCase()
  if (normalized.length === 0) {
    return [...items]
  }
  return items.filter((item) => {
    const haystack = [
      item.label,
      item.group,
      item.description ?? '',
      ...item.keywords,
    ]
      .join(' ')
      .toLowerCase()
    return haystack.includes(normalized)
  })
}

export function groupCommands(
  items: readonly CommandItem[],
): Partial<Record<CommandGroup, CommandItem[]>> {
  const groups: Partial<Record<CommandGroup, CommandItem[]>> = {}
  for (const item of items) {
    const list = groups[item.group] ?? []
    list.push(item)
    groups[item.group] = list
  }
  return groups
}
