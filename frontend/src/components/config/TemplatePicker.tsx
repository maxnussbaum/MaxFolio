import * as React from 'react'
import { Eye } from 'lucide-react'
import {
  formatConfigValue,
  type ConfigSchemaDescriptor,
  type ConfigTemplateDescriptor,
} from '../../domain/configSchema'
import {
  Badge,
  Button,
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '../ui'

export interface TemplatePickerProps {
  schema: ConfigSchemaDescriptor
  templates: readonly ConfigTemplateDescriptor[]
  onApplyTemplate: (template: ConfigTemplateDescriptor) => void
}

export function TemplatePicker({ schema, templates, onApplyTemplate }: TemplatePickerProps) {
  const [previewTemplate, setPreviewTemplate] = React.useState<ConfigTemplateDescriptor | null>(
    null,
  )

  const fieldMap = React.useMemo(
    () => new Map(schema.fields.map((f) => [f.key, f])),
    [schema.fields],
  )

  if (templates.length === 0) {
    return null
  }

  return (
    <div className="flex flex-col gap-2">
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {templates.map((tpl) => (
          <div
            key={tpl.template_id}
            className="flex flex-col justify-between gap-2 rounded-lg border border-line bg-panel p-3"
          >
            <div className="flex flex-col gap-1">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <strong className="text-sm text-ink">{tpl.title}</strong>
                <Badge variant="outline">v{tpl.version}</Badge>
              </div>
              <p className="m-0 text-xs text-muted">{tpl.summary}</p>
              <div className="text-[11px] text-muted">
                Effective {tpl.effective_date} · hash{' '}
                <code className="font-mono text-ink">{tpl.content_hash.slice(0, 10)}</code>
              </div>
            </div>
            <div className="flex flex-wrap gap-2 pt-1">
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => setPreviewTemplate(tpl)}
              >
                <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                Preview
              </Button>
              <Button
                type="button"
                size="sm"
                variant="default"
                onClick={() => onApplyTemplate(tpl)}
              >
                Apply as draft
              </Button>
            </div>
          </div>
        ))}
      </div>

      <Dialog
        open={previewTemplate !== null}
        onOpenChange={(open) => {
          if (!open) setPreviewTemplate(null)
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{previewTemplate?.title ?? 'Template preview'}</DialogTitle>
            <DialogDescription>
              Version {previewTemplate?.version} · Effective {previewTemplate?.effective_date} ·{' '}
              {previewTemplate?.changelog_note}
            </DialogDescription>
          </DialogHeader>
          {previewTemplate && (
            <div className="mt-2 flex flex-col gap-3">
              <div className="max-h-64 overflow-y-auto rounded-md border border-line bg-bg p-3">
                <dl className="m-0 grid grid-cols-1 gap-2 text-xs sm:grid-cols-2">
                  {Object.entries(previewTemplate.values).map(([key, val]) => {
                    const field = fieldMap.get(key)
                    return (
                      <div key={key} className="border-b border-line pb-1.5">
                        <dt className="text-muted">{field?.label ?? key}</dt>
                        <dd className="m-0 font-mono font-medium text-ink">
                          {formatConfigValue(val, field)}
                        </dd>
                      </div>
                    )
                  })}
                </dl>
              </div>
              <div className="flex justify-end gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  onClick={() => setPreviewTemplate(null)}
                >
                  Close
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="default"
                  onClick={() => {
                    onApplyTemplate(previewTemplate)
                    setPreviewTemplate(null)
                  }}
                >
                  Apply as draft
                </Button>
              </div>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  )
}
