import * as React from 'react'
import { Alert, Badge, Button, Input, NativeSelect } from './components/ui'
import { WidgetCard } from './components/WidgetCard'
import { IntentConsolidationSection } from './IntentConsolidationSection'
import { OrderGraphSection } from './OrderGraphSection'
import { PlanAuthorizationSection } from './PlanAuthorizationSection'
import {
  type AllocationTemplateRecordResponse,
  useCloneAllocationTemplate,
  useListAllocationTemplates,
} from './generated/api'

function formatError(err: unknown): string {
  if (err && typeof err === 'object' && 'response' in err) {
    const resp = (err as { response?: { data?: { detail?: unknown } } }).response
    if (resp?.data?.detail !== undefined) {
      return typeof resp.data.detail === 'string'
        ? resp.data.detail
        : JSON.stringify(resp.data.detail)
    }
  }
  if (err instanceof Error) return err.message
  return 'Request failed'
}

export function PortfolioPanel() {
  const templatesQuery = useListAllocationTemplates({ query: { retry: 1 } })
  const cloneMutation = useCloneAllocationTemplate()

  const templates = React.useMemo<AllocationTemplateRecordResponse[]>(() => {
    const raw = templatesQuery.data?.data
    return Array.isArray(raw) ? raw : []
  }, [templatesQuery.data])

  const [selectedKey, setSelectedKey] = React.useState<string>('')
  const activeTemplate = React.useMemo(() => {
    if (selectedKey) {
      const found = templates.find((t) => `${t.template_id}@${t.version}` === selectedKey)
      if (found) return found
    }
    return templates[0] ?? null
  }, [selectedKey, templates])

  const [newTemplateId, setNewTemplateId] = React.useState<string>('three_fund_custom')
  const [newVersion, setNewVersion] = React.useState<string>('1.1.0')
  const [newName, setNewName] = React.useState<string>('Three-Fund Custom')
  const [usWeight, setUsWeight] = React.useState<string>('0.7000')
  const [intlWeight, setIntlWeight] = React.useState<string>('0.2000')
  const [bondWeight, setBondWeight] = React.useState<string>('0.1000')
  const [cloneMessage, setCloneMessage] = React.useState<string | null>(null)
  const [cloneError, setCloneError] = React.useState<string | null>(null)

  const handleClone = React.useCallback(async () => {
    if (!activeTemplate) return
    setCloneMessage(null)
    setCloneError(null)
    try {
      const res = await cloneMutation.mutateAsync({
        data: {
          source_template_id: activeTemplate.template_id,
          source_version: activeTemplate.version,
          new_template_id: newTemplateId.trim(),
          new_version: newVersion.trim(),
          new_name: newName.trim() || null,
          override_children: [
            {
              node_id: 'us_equity',
              label: 'US Equity',
              weight: { value: usWeight.trim(), scale: 4 },
              node: {
                kind: 'role',
                role: 'us_equity',
                description: 'Broad US equity market exposure',
              },
            },
            {
              node_id: 'intl_equity',
              label: 'International Equity',
              weight: { value: intlWeight.trim(), scale: 4 },
              node: {
                kind: 'role',
                role: 'intl_equity',
                description: 'Broad international (ex-US) equity market exposure',
              },
            },
            {
              node_id: 'broad_bond',
              label: 'Broad Bond',
              weight: { value: bondWeight.trim(), scale: 4 },
              node: {
                kind: 'role',
                role: 'broad_bond',
                description: 'Broad investment-grade fixed income exposure',
              },
            },
          ],
          persist: true,
        },
      })
      if (res.status === 200 && res.data) {
        const created = res.data
        setCloneMessage(
          `Cloned ${created.template_id}@${created.version} (hash ${created.content_hash.slice(0, 12)})`,
        )
        setSelectedKey(`${created.template_id}@${created.version}`)
        await templatesQuery.refetch()
      } else {
        setCloneError(`Clone request returned status ${res.status}`)
      }
    } catch (err) {
      setCloneError(formatError(err))
    }
  }, [
    activeTemplate,
    bondWeight,
    cloneMutation,
    intlWeight,
    newName,
    newTemplateId,
    newVersion,
    templatesQuery,
    usWeight,
  ])

  return (
    <div className="flex flex-col gap-4">
      <Alert>
        Role-based allocation templates · execution disabled · no accounts or tickers bound.
      </Alert>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <WidgetCard title="Allocation templates">
          <div className="flex flex-col gap-3">
            {templatesQuery.isLoading ? (
              <p className="text-sm text-muted">Loading templates…</p>
            ) : templatesQuery.isError ? (
              <Alert variant="danger">Failed to load allocation templates.</Alert>
            ) : templates.length === 0 ? (
              <p className="text-sm text-muted">No templates available.</p>
            ) : (
              <>
                <label className="flex flex-col gap-1 text-xs text-muted">
                  <span>Active template version</span>
                  <NativeSelect
                    aria-label="Active template version"
                    value={
                      activeTemplate
                        ? `${activeTemplate.template_id}@${activeTemplate.version}`
                        : ''
                    }
                    onChange={(event) => setSelectedKey(event.target.value)}
                  >
                    {templates.map((tpl) => {
                      const key = `${tpl.template_id}@${tpl.version}`
                      return (
                        <option key={key} value={key}>
                          {tpl.name} ({tpl.template_id}@{tpl.version})
                        </option>
                      )
                    })}
                  </NativeSelect>
                </label>

                {activeTemplate ? (
                  <div className="flex flex-col gap-2 text-sm">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant="accent">v{activeTemplate.version}</Badge>
                      <Badge variant="neutral">
                        {activeTemplate.compiled.sleeve_default ? '100% single sleeve' : 'multi-sleeve'}
                      </Badge>
                      {activeTemplate.is_synthetic_template ? (
                        <Badge variant="neutral">synthetic template</Badge>
                      ) : null}
                      {activeTemplate.compiled.unbound_roles.length > 0 ? (
                        <Badge variant="warning">
                          {activeTemplate.compiled.unbound_roles.length} unbound roles
                        </Badge>
                      ) : null}
                    </div>
                    <p className="font-mono text-xs text-muted">
                      Hash: {activeTemplate.content_hash.slice(0, 16)}…
                    </p>
                    {activeTemplate.cloned_from_hash ? (
                      <p className="font-mono text-xs text-muted">
                        Cloned from: {activeTemplate.cloned_from_template_id}@
                        {activeTemplate.cloned_from_version} (
                        {activeTemplate.cloned_from_hash.slice(0, 12)}…)
                      </p>
                    ) : null}

                    <div className="overflow-x-auto">
                      <table className="w-full text-left text-xs">
                        <thead>
                          <tr className="border-b border-line text-muted">
                            <th className="py-1 pr-2">Exposure</th>
                            <th className="py-1 pr-2">Kind</th>
                            <th className="py-1 pr-2">Target weight</th>
                          </tr>
                        </thead>
                        <tbody>
                          {activeTemplate.compiled.exposures.map((exp) => (
                            <tr key={`${exp.kind}:${exp.key}`} className="border-b border-line/50">
                              <td className="py-1 pr-2 font-medium">{exp.key}</td>
                              <td className="py-1 pr-2">{exp.kind}</td>
                              <td className="py-1 pr-2 font-mono">{exp.weight.value}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    {activeTemplate.compiled.cash_buffer_weight ? (
                      <p className="text-xs text-muted">
                        Cash reserve buffer: {activeTemplate.compiled.cash_buffer_weight.value}
                      </p>
                    ) : null}
                  </div>
                ) : null}
              </>
            )}
          </div>
        </WidgetCard>

        <WidgetCard title="Clone &amp; version">
          <div className="flex flex-col gap-3">
            <label className="flex flex-col gap-1 text-xs text-muted">
              <span>New template ID</span>
              <Input
                aria-label="New template ID"
                value={newTemplateId}
                onChange={(e) => setNewTemplateId(e.target.value)}
              />
            </label>
            <div className="grid grid-cols-2 gap-2">
              <label className="flex flex-col gap-1 text-xs text-muted">
                <span>New version</span>
                <Input
                  aria-label="New version"
                  value={newVersion}
                  onChange={(e) => setNewVersion(e.target.value)}
                />
              </label>
              <label className="flex flex-col gap-1 text-xs text-muted">
                <span>Display name</span>
                <Input
                  aria-label="Display name"
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                />
              </label>
            </div>
            <div className="grid grid-cols-3 gap-2">
              <label className="flex flex-col gap-1 text-xs text-muted">
                <span>US Equity weight</span>
                <Input
                  aria-label="US Equity weight"
                  value={usWeight}
                  onChange={(e) => setUsWeight(e.target.value)}
                />
              </label>
              <label className="flex flex-col gap-1 text-xs text-muted">
                <span>Intl Equity weight</span>
                <Input
                  aria-label="Intl Equity weight"
                  value={intlWeight}
                  onChange={(e) => setIntlWeight(e.target.value)}
                />
              </label>
              <label className="flex flex-col gap-1 text-xs text-muted">
                <span>Broad Bond weight</span>
                <Input
                  aria-label="Broad Bond weight"
                  value={bondWeight}
                  onChange={(e) => setBondWeight(e.target.value)}
                />
              </label>
            </div>
            <Button
              type="button"
              onClick={handleClone}
              disabled={!activeTemplate || cloneMutation.isPending}
            >
              {cloneMutation.isPending ? 'Cloning…' : 'Clone template'}
            </Button>
            {cloneMessage ? <Alert variant="success">{cloneMessage}</Alert> : null}
            {cloneError ? <Alert variant="danger">{cloneError}</Alert> : null}
          </div>
        </WidgetCard>
      </div>
      <IntentConsolidationSection />
      <PlanAuthorizationSection />
      <OrderGraphSection />
    </div>
  )
}
