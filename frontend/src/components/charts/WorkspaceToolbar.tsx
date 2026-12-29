import * as React from 'react'
import { Download, Eye, RotateCcw, Save, Trash2, Upload } from 'lucide-react'
import { getChartEntry } from '../../domain/chartCatalog'
import type { DateRangePreset } from '../../domain/chartSync'
import {
  Alert,
  Badge,
  Button,
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  Input,
  NativeSelect,
} from '../ui'
import { useChartSync } from './ChartSyncProvider'
import { useWorkspace } from './WorkspaceProvider'

const PRESET_OPTIONS: readonly Exclude<DateRangePreset, 'custom'>[] = ['1M', '3M', '6M', 'ALL']

export function WorkspaceToolbar() {
  const {
    store,
    activeWorkspace,
    selectWorkspace,
    saveWorkspaceAs,
    deleteWorkspace,
    resetWorkspaces,
    toggleActiveWidgetVisibility,
    exportJson,
    importJson,
  } = useWorkspace()
  const {
    range,
    setPreset,
    setCustomRange,
    asOfDate,
    setAsOfDate,
    resetToLatest,
    earliestDate,
    latestDate,
    isHistorical,
  } = useChartSync()

  const [newName, setNewName] = React.useState('')
  const [notice, setNotice] = React.useState<string | null>(null)
  const [error, setError] = React.useState<string | null>(null)
  const [ioDialogOpen, setIoDialogOpen] = React.useState(false)
  const [ioText, setIoText] = React.useState('')

  const handleSaveAs = (event: React.FormEvent) => {
    event.preventDefault()
    const result = saveWorkspaceAs(newName)
    if (result.ok) {
      setNewName('')
      setError(null)
      setNotice(`Saved workspace "${result.workspace.name}".`)
    } else {
      setError(result.error)
      setNotice(null)
    }
  }

  const handleOpenExport = () => {
    setIoText(exportJson())
    setError(null)
    setNotice(null)
    setIoDialogOpen(true)
  }

  const handleImport = () => {
    const result = importJson(ioText)
    if (result.ok) {
      setIoDialogOpen(false)
      setError(null)
      setNotice(`Imported ${result.value.workspaces.length} saved workspace(s).`)
    } else {
      setError(result.error)
    }
  }

  return (
    <div className="flex flex-col gap-3 rounded-lg border border-line bg-panel-muted p-3">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex flex-wrap items-end gap-2">
          <label className="flex flex-col gap-1 text-xs font-medium text-muted">
            Saved workspace
            <NativeSelect
              aria-label="Saved workspace"
              value={activeWorkspace.id}
              onChange={(event) => {
                selectWorkspace(event.target.value)
                setNotice(null)
                setError(null)
              }}
            >
              {store.workspaces.map((ws) => (
                <option key={ws.id} value={ws.id}>
                  {ws.name}
                </option>
              ))}
            </NativeSelect>
          </label>

          <form onSubmit={handleSaveAs} className="flex items-end gap-1.5">
            <label className="flex flex-col gap-1 text-xs font-medium text-muted">
              Save as
              <Input
                value={newName}
                onChange={(event) => setNewName(event.target.value)}
                placeholder="New workspace name"
                className="h-9 w-44"
              />
            </label>
            <Button type="submit" size="sm" variant="outline" className="h-9">
              <Save className="h-3.5 w-3.5" aria-hidden="true" />
              Save
            </Button>
          </form>

          {activeWorkspace.id !== 'ws_default' && store.workspaces.length > 1 && (
            <Button
              size="sm"
              variant="ghost"
              className="h-9 text-danger"
              aria-label={`Delete workspace ${activeWorkspace.name}`}
              onClick={() => {
                deleteWorkspace(activeWorkspace.id)
                setError(null)
                setNotice(`Deleted workspace "${activeWorkspace.name}".`)
              }}
            >
              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
              Delete
            </Button>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <Button size="sm" variant="outline" onClick={handleOpenExport}>
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            Export / Import JSON
          </Button>
          <Button
            size="sm"
            variant="ghost"
            onClick={() => {
              resetWorkspaces()
              resetToLatest()
              setNotice('Reset workspaces to default synthetic layouts.')
              setError(null)
            }}
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            Reset
          </Button>
        </div>
      </div>

      <div className="flex flex-wrap items-end justify-between gap-3 border-t border-line pt-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-medium text-muted">Range:</span>
          <div className="inline-flex items-center gap-1" role="group" aria-label="Synchronized date range presets">
            {PRESET_OPTIONS.map((preset) => (
              <Button
                key={preset}
                size="sm"
                variant={range.preset === preset ? 'default' : 'outline'}
                aria-pressed={range.preset === preset}
                onClick={() => setPreset(preset)}
                className="h-8 px-2.5 text-xs"
              >
                {preset}
              </Button>
            ))}
          </div>
          <label className="inline-flex items-center gap-1 text-xs text-muted">
            From
            <Input
              type="date"
              aria-label="Range start date"
              value={range.startDate}
              min={earliestDate}
              max={latestDate}
              onChange={(event) => setCustomRange(event.target.value, range.endDate)}
              className="h-8 w-36 text-xs"
            />
          </label>
          <label className="inline-flex items-center gap-1 text-xs text-muted">
            To
            <Input
              type="date"
              aria-label="Range end date"
              value={range.endDate}
              min={earliestDate}
              max={latestDate}
              onChange={(event) => setCustomRange(range.startDate, event.target.value)}
              className="h-8 w-36 text-xs"
            />
          </label>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <label className="inline-flex items-center gap-1.5 text-xs text-muted">
            As-of date
            <Input
              type="date"
              aria-label="Historical as-of date"
              value={asOfDate ?? latestDate}
              min={earliestDate}
              max={latestDate}
              onChange={(event) => setAsOfDate(event.target.value || null)}
              className="h-8 w-36 text-xs"
            />
          </label>
          <Badge variant={isHistorical ? 'warning' : 'accent'}>
            {isHistorical ? 'Historical mode' : 'Latest'}
          </Badge>
          {isHistorical && (
            <Button size="sm" variant="outline" className="h-8 text-xs" onClick={resetToLatest}>
              Jump to latest
            </Button>
          )}
        </div>
      </div>

      {activeWorkspace.hiddenWidgets.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 border-t border-line pt-2 text-xs text-muted">
          <span>Hidden widgets:</span>
          {activeWorkspace.hiddenWidgets.map((id) => {
            const entry = getChartEntry(id)
            return (
              <Button
                key={id}
                size="sm"
                variant="outline"
                className="h-7 px-2 text-xs"
                onClick={() => toggleActiveWidgetVisibility(id)}
              >
                <Eye className="h-3 w-3" aria-hidden="true" />
                Restore {entry.title}
              </Button>
            )
          })}
        </div>
      )}

      {notice && <Alert variant="info">{notice}</Alert>}
      {error && !ioDialogOpen && <Alert variant="danger">{error}</Alert>}

      <Dialog
        open={ioDialogOpen}
        onOpenChange={(nextOpen) => {
          setIoDialogOpen(nextOpen)
          if (!nextOpen) {
            setError(null)
          }
        }}
      >
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>Export / Import Workspaces JSON</DialogTitle>
            <DialogDescription>
              Stores non-sensitive layout metadata, widget visibility, range preset, and optional
              as-of date only.
            </DialogDescription>
          </DialogHeader>
          <div className="flex flex-col gap-3">
            <label className="flex flex-col gap-1 text-xs font-medium text-muted">
              Workspace store JSON
              <textarea
                aria-label="Workspace JSON payload"
                rows={10}
                value={ioText}
                onChange={(event) => setIoText(event.target.value)}
                className="w-full rounded-md border border-line bg-bg p-2 font-mono text-xs text-ink"
              />
            </label>
            {error && <Alert variant="danger">{error}</Alert>}
            <div className="flex justify-end gap-2">
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  setIoDialogOpen(false)
                  setError(null)
                }}
              >
                Cancel
              </Button>
              <Button variant="default" size="sm" onClick={handleImport}>
                <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                Import JSON
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  )
}
