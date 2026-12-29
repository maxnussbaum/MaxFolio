import * as React from 'react'
import { ConfigWizard } from './components/config/ConfigWizard'
import { PrivacyValue } from './components/PrivacyValue'
import { Alert, Badge, Button, Input, NativeSelect } from './components/ui'
import { WidgetCard } from './components/WidgetCard'
import { BUNDLED_ONBOARDING_SCHEMA } from './domain/configFixtures'
import { ProviderPoliciesSection } from './ProviderPoliciesSection'
import {
  type AccountEligibilityCheckResponse,
  type AggregateAccountsResponse,
  type ImportPreviewRequestFormat,
  type ImportPreviewResponse,
  useAggregateAccounts,
  useCheckAccountOrderEligibility,
  useCommitAccountImport,
  useGetAccountTaxTypes,
  useListAccountGroups,
  useListAccountProviders,
  useListAccounts,
  useListHouseholdOwners,
  useListOnboardingDrafts,
  usePreviewAccountImport,
} from './generated/api'

const SAMPLE_CSV_WITH_DUPLICATE = [
  'tx_kind,symbol,quantity,price,amount,currency,trade_date,external_tx_id',
  'buy,EQ_CORE,10,100,1000,USD,2026-01-10,SYNTH-TX-1',
  'buy,EQ_CORE,10.00,100.0,1000.00,USD,2026-01-10,SYNTH-TX-1',
  'dividend,EQ_CORE,0,,25.50,USD,2026-01-12,SYNTH-TX-2',
].join('\n')

export function AccountsPanel() {
  const [selectedAccountId, setSelectedAccountId] = React.useState<string>('')
  const [importFormat, setImportFormat] = React.useState<ImportPreviewRequestFormat>('csv')
  const [importFilename, setImportFilename] = React.useState<string>('synthetic_statement.csv')
  const [importContent, setImportContent] = React.useState<string>(SAMPLE_CSV_WITH_DUPLICATE)
  const [previewResult, setPreviewResult] = React.useState<ImportPreviewResponse | null>(null)
  const [importMessage, setImportMessage] = React.useState<string | null>(null)
  const [aggResult, setAggResult] = React.useState<AggregateAccountsResponse | null>(null)
  const [eligResult, setEligResult] = React.useState<AccountEligibilityCheckResponse | null>(null)
  const [wizardNotice, setWizardNotice] = React.useState<string | null>(null)

  const taxTypesQuery = useGetAccountTaxTypes({ query: { retry: 1 } })
  const providersQuery = useListAccountProviders({ query: { retry: 1 } })
  const ownersQuery = useListHouseholdOwners({ query: { retry: 1 } })
  const groupsQuery = useListAccountGroups({ query: { retry: 1 } })
  const accountsQuery = useListAccounts({ query: { retry: 1 } })
  const draftsQuery = useListOnboardingDrafts({ query: { retry: 1 } })

  const previewMutation = usePreviewAccountImport()
  const commitMutation = useCommitAccountImport()
  const aggregateMutation = useAggregateAccounts()
  const eligibilityMutation = useCheckAccountOrderEligibility()

  const accounts = accountsQuery.data?.status === 200 ? accountsQuery.data.data : []
  const owners = ownersQuery.data?.status === 200 ? ownersQuery.data.data : []
  const groups = groupsQuery.data?.status === 200 ? groupsQuery.data.data : []
  const providers = providersQuery.data?.status === 200 ? providersQuery.data.data : []
  const drafts = draftsQuery.data?.status === 200 ? draftsQuery.data.data : []
  const taxPack = taxTypesQuery.data?.status === 200 ? taxTypesQuery.data.data : null

  const activeAccountId = selectedAccountId || accounts[0]?.account_id || ''
  const onboardingSchema = BUNDLED_ONBOARDING_SCHEMA

  const handlePreviewImport = async () => {
    if (!activeAccountId) {
      setImportMessage('Create or select an account before previewing imports.')
      return
    }
    setImportMessage(null)
    try {
      const resp = await previewMutation.mutateAsync({
        accountId: activeAccountId,
        data: {
          format: importFormat,
          filename: importFilename,
          content: importContent,
          content_encoding: 'utf8',
          completeness_flag: 'partial',
        },
      })
      if (resp.status === 200) {
        setPreviewResult(resp.data)
      }
    } catch {
      setImportMessage('Import preview failed. Verify format and payload syntax.')
    }
  }

  const handleCommitImport = async () => {
    if (!activeAccountId || !previewResult) {
      return
    }
    setImportMessage(null)
    try {
      const resp = await commitMutation.mutateAsync({
        accountId: activeAccountId,
        importId: previewResult.import_id,
      })
      if (resp.status === 200) {
        setImportMessage(
          `Committed ${resp.data.committed_rows} new row(s); skipped ${resp.data.skipped_duplicate_rows} duplicate(s).`,
        )
        setPreviewResult({
          ...previewResult,
          status: 'committed',
          committed_at: resp.data.committed_at,
        })
      }
    } catch {
      setImportMessage('Import commit failed.')
    }
  }

  const handleAggregate = async () => {
    try {
      const resp = await aggregateMutation.mutateAsync({
        data: {
          account_ids: accounts.map((a) => a.account_id),
          base_currency: 'USD',
          cash_balances: [],
        },
      })
      if (resp.status === 200) {
        setAggResult(resp.data)
      }
    } catch {
      setAggResult(null)
    }
  }

  const handleCheckEligibility = async () => {
    if (!activeAccountId) {
      return
    }
    try {
      const resp = await eligibilityMutation.mutateAsync({
        accountId: activeAccountId,
        data: {
          symbol: 'EQ_CORE',
          quantity: '1',
          expected_price: '100',
          order_type: 'market',
          execution_mode: 'live_shadow',
        },
      })
      if (resp.status === 200) {
        setEligResult(resp.data)
      }
    } catch {
      setEligResult(null)
    }
  }

  return (
    <section aria-label="Accounts" className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-semibold">Accounts &amp; Onboarding</h1>
          <p className="text-sm text-muted">
            Onboard manual and direct accounts with resumable plain-language setup, duplicate-aware
            imports, and fail-closed read-only aggregation. Synthetic data only before M23a.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Badge variant="outline">Direct only (no aggregator)</Badge>
          <Badge variant="outline">Execution disabled</Badge>
          {drafts.length > 0 && (
            <Badge variant="neutral">{drafts.length} saved draft(s)</Badge>
          )}
        </div>
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <WidgetCard
          title="Resumable Onboarding Wizard"
          description="Step through account setup in plain language and revisit any section anytime."
        >
          <div className="flex flex-col gap-3">
            {wizardNotice && (
              <Alert variant="info" role="status">
                {wizardNotice}
              </Alert>
            )}
            <ConfigWizard
              schema={onboardingSchema}
              onComplete={(values) => {
                const label = String(values.account_label ?? 'Synthetic Account')
                setWizardNotice(
                  `Onboarding draft completed for "${label}". Read-only posture preserved (zero orders generated).`,
                )
              }}
            />
          </div>
        </WidgetCard>

        <WidgetCard
          title="Accounts, Owners & Groups"
          description="Single-owner household relations with explicit visibility controls and read-only constraints."
        >
          <div className="flex flex-col gap-4">
            <div className="flex flex-wrap gap-2 text-xs text-muted">
              <span>Owners: {owners.length}</span>
              <span>·</span>
              <span>Groups: {groups.length}</span>
              <span>·</span>
              <span>Providers: {providers.length}</span>
              {taxPack && (
                <>
                  <span>·</span>
                  <span>
                    Tax types: {taxPack.tax_types.length} (v{taxPack.version})
                  </span>
                </>
              )}
            </div>

            {accounts.length === 0 ? (
              <Alert variant="info">
                No accounts registered yet. Complete onboarding or create synthetic accounts via API.
              </Alert>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-line text-muted">
                      <th className="py-1.5 pr-3 font-medium">Account</th>
                      <th className="py-1.5 pr-3 font-medium">Provider</th>
                      <th className="py-1.5 pr-3 font-medium">Permission</th>
                      <th className="py-1.5 font-medium">Completeness</th>
                    </tr>
                  </thead>
                  <tbody>
                    {accounts.map((acct) => (
                      <tr key={acct.account_id} className="border-b border-line/60">
                        <td className="py-1.5 pr-3 font-medium">{acct.label}</td>
                        <td className="py-1.5 pr-3 text-muted">{acct.provider_id}</td>
                        <td className="py-1.5 pr-3">
                          <Badge variant={acct.read_only ? 'neutral' : 'outline'}>
                            {acct.read_only ? 'Read-only' : acct.permission_level}
                          </Badge>
                        </td>
                        <td className="py-1.5">{acct.history_completeness}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            <div className="flex flex-wrap items-center gap-2 pt-2">
              <Button type="button" size="sm" onClick={() => void handleAggregate()}>
                Aggregate holdings (read-only)
              </Button>
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={!activeAccountId}
                onClick={() => void handleCheckEligibility()}
              >
                Check order eligibility
              </Button>
            </div>

            {aggResult && (
              <div className="rounded border border-line bg-bg/50 p-3 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold">Aggregated total ({aggResult.base_currency})</span>
                  <span className="font-mono font-semibold">
                    <PrivacyValue>{`$${aggResult.total_value}`}</PrivacyValue>
                  </span>
                </div>
                <div className="mt-1 flex flex-wrap gap-3 text-muted">
                  <span>
                    Positions: <PrivacyValue>{`$${aggResult.total_positions_value}`}</PrivacyValue>
                  </span>
                  <span>
                    Cash: <PrivacyValue>{`$${aggResult.total_cash_value}`}</PrivacyValue>
                  </span>
                  <span>Proposed orders: {aggResult.proposed_orders_count}</span>
                </div>
                {aggResult.excluded_from_orders.length > 0 && (
                  <p className="mt-1 text-muted">
                    Excluded from order generation (read-only):{' '}
                    {aggResult.excluded_from_orders.join(', ')}
                  </p>
                )}
              </div>
            )}

            {eligResult && (
              <Alert variant={eligResult.eligible ? 'info' : 'warning'} role="status">
                <div className="flex flex-col gap-1 text-xs">
                  <strong>
                    {eligResult.eligible ? 'Eligible' : 'Rejected fail-closed'} —{' '}
                    {eligResult.account_id}
                  </strong>
                  {eligResult.reasons.map((r) => (
                    <span key={r}>{r}</span>
                  ))}
                  {eligResult.manual_fallback_guidance && (
                    <span className="text-muted">{eligResult.manual_fallback_guidance}</span>
                  )}
                </div>
              </Alert>
            )}
          </div>
        </WidgetCard>
      </div>

      <WidgetCard
        title="Direct Import Preview & Deduplication"
        description="Preview CSV, XLSX, JSON, or OFX statements and verify duplicate counts before committing."
      >
        <div className="flex flex-col gap-3">
          <div className="grid gap-3 md:grid-cols-3">
            <label className="flex flex-col gap-1 text-xs">
              <span className="text-muted">Target account</span>
              <NativeSelect
                aria-label="Import target account"
                value={activeAccountId}
                onChange={(e) => setSelectedAccountId(e.target.value)}
              >
                {accounts.length === 0 && <option value="">No accounts</option>}
                {accounts.map((acct) => (
                  <option key={acct.account_id} value={acct.account_id}>
                    {acct.label} ({acct.account_id})
                  </option>
                ))}
              </NativeSelect>
            </label>
            <label className="flex flex-col gap-1 text-xs">
              <span className="text-muted">Format</span>
              <NativeSelect
                aria-label="Import format"
                value={importFormat}
                onChange={(e) => setImportFormat(e.target.value as ImportPreviewRequestFormat)}
              >
                <option value="csv">CSV</option>
                <option value="xlsx">XLSX (base64)</option>
                <option value="json">JSON</option>
                <option value="ofx">OFX</option>
              </NativeSelect>
            </label>
            <label className="flex flex-col gap-1 text-xs">
              <span className="text-muted">Filename</span>
              <Input
                aria-label="Import filename"
                value={importFilename}
                onChange={(e) => setImportFilename(e.target.value)}
              />
            </label>
          </div>

          <label className="flex flex-col gap-1 text-xs">
            <span className="text-muted">Statement payload (synthetic fixture)</span>
            <textarea
              aria-label="Import payload"
              rows={5}
              className="rounded border border-line bg-bg p-2 font-mono text-xs"
              value={importContent}
              onChange={(e) => setImportContent(e.target.value)}
            />
          </label>

          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              size="sm"
              disabled={!activeAccountId || previewMutation.isPending}
              onClick={() => void handlePreviewImport()}
            >
              Preview import
            </Button>
            {previewResult && previewResult.status === 'previewed' && (
              <Button
                type="button"
                size="sm"
                variant="outline"
                disabled={commitMutation.isPending}
                onClick={() => void handleCommitImport()}
              >
                Commit {previewResult.new_rows} new row(s)
              </Button>
            )}
          </div>

          {importMessage && (
            <Alert variant="info" role="status">
              {importMessage}
            </Alert>
          )}

          {previewResult && (
            <div className="flex flex-col gap-2 rounded border border-line bg-bg/50 p-3 text-xs">
              <div className="flex flex-wrap gap-3 font-medium">
                <span>Total: {previewResult.total_rows}</span>
                <span>New: {previewResult.new_rows}</span>
                <span>Duplicate in batch: {previewResult.duplicate_in_batch_rows}</span>
                <span>Duplicate existing: {previewResult.duplicate_existing_rows}</span>
                <span>Invalid: {previewResult.invalid_rows}</span>
                <Badge variant="outline">{previewResult.status}</Badge>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-line text-muted">
                      <th className="py-1 pr-2">#</th>
                      <th className="py-1 pr-2">Classification</th>
                      <th className="py-1 pr-2">Symbol</th>
                      <th className="py-1 pr-2">Kind</th>
                      <th className="py-1 pr-2">Date</th>
                      <th className="py-1">Reason</th>
                    </tr>
                  </thead>
                  <tbody>
                    {previewResult.rows.map((row) => (
                      <tr key={`${row.row_index}-${row.fingerprint}`} className="border-b border-line/40">
                        <td className="py-1 pr-2">{row.row_index}</td>
                        <td className="py-1 pr-2">
                          <Badge
                            variant={row.classification === 'new' ? 'neutral' : 'outline'}
                          >
                            {row.classification}
                          </Badge>
                        </td>
                        <td className="py-1 pr-2">{row.candidate.symbol ?? '—'}</td>
                        <td className="py-1 pr-2">{row.candidate.tx_kind}</td>
                        <td className="py-1 pr-2">{row.candidate.trade_date || '—'}</td>
                        <td className="py-1 text-muted">{row.reason ?? 'Ready to commit'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      </WidgetCard>

      <ProviderPoliciesSection
        accountId={activeAccountId}
        providerId={
          accounts.find((a) => a.account_id === activeAccountId)?.provider_id ?? ''
        }
      />
    </section>
  )
}
