import { ChevronLeft, ChevronRight } from 'lucide-react'
import { formatCurrency, formatDate, formatPercent } from '../../domain/format'
import { TIME_SERIES_FIXTURE_VERSION } from '../../domain/timeSeriesFixtures'
import { usePreferences } from '../PreferencesProvider'
import { PrivacyValue } from '../PrivacyValue'
import {
  Badge,
  Button,
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '../ui'
import { useChartSync } from './ChartSyncProvider'
import { HistoricalModeGuard } from './HistoricalModeGuard'

export function EvidenceDrilldownDialog() {
  const { prefs } = usePreferences()
  const { series, selectedPoint, selectedDate, setSelectedDate, setAsOfDate } = useChartSync()

  const open = selectedDate !== null && selectedPoint !== null
  const idx = selectedPoint ? series.findIndex((pt) => pt.date === selectedPoint.date) : -1
  const prevDate = idx > 0 ? series[idx - 1]?.date ?? null : null
  const nextDate = idx >= 0 && idx < series.length - 1 ? series[idx + 1]?.date ?? null : null

  const statusVariant =
    selectedPoint?.provenance.status === 'unknown'
      ? 'danger'
      : selectedPoint?.provenance.status === 'delayed'
        ? 'warning'
        : 'accent'

  return (
    <Dialog
      open={open}
      onOpenChange={(nextOpen) => {
        if (!nextOpen) {
          setSelectedDate(null)
        }
      }}
    >
      <DialogContent className="max-w-xl">
        <DialogHeader>
          <DialogTitle>
            Dated evidence ·{' '}
            {selectedPoint
              ? formatDate(selectedPoint.date, { locale: prefs.locale })
              : ''}
          </DialogTitle>
          <DialogDescription>
            Deterministic provenance snapshot from fixture{' '}
            <strong>{TIME_SERIES_FIXTURE_VERSION}</strong>.
          </DialogDescription>
        </DialogHeader>

        {selectedPoint && (
          <div className="flex flex-col gap-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="inline-flex items-center gap-1">
                <Button
                  size="sm"
                  variant="outline"
                  disabled={!prevDate}
                  onClick={() => prevDate && setSelectedDate(prevDate)}
                  aria-label="Previous date evidence"
                >
                  <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                  Prev
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  disabled={!nextDate}
                  onClick={() => nextDate && setSelectedDate(nextDate)}
                  aria-label="Next date evidence"
                >
                  Next
                  <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Button>
              </div>
              <Button
                size="sm"
                variant="outline"
                onClick={() => {
                  setAsOfDate(selectedPoint.date)
                  setSelectedDate(null)
                }}
              >
                Inspect as historical as-of
              </Button>
            </div>

            <dl className="grid grid-cols-2 gap-3 rounded-md border border-line bg-panel-muted p-3 text-xs">
              <div>
                <dt className="text-muted">Portfolio Value</dt>
                <dd className="mt-0.5 text-sm font-semibold tabular-nums text-ink">
                  <PrivacyValue>
                    {formatCurrency(selectedPoint.portfolioValue, {
                      locale: prefs.locale,
                      masked: prefs.privacyMask,
                    })}
                  </PrivacyValue>
                </dd>
              </div>
              <div>
                <dt className="text-muted">Benchmark Value</dt>
                <dd className="mt-0.5 text-sm font-semibold tabular-nums text-ink">
                  <PrivacyValue>
                    {formatCurrency(selectedPoint.benchmarkValue, {
                      locale: prefs.locale,
                      masked: prefs.privacyMask,
                    })}
                  </PrivacyValue>
                </dd>
              </div>
              <div>
                <dt className="text-muted">Daily Return</dt>
                <dd className="mt-0.5 font-medium tabular-nums text-ink">
                  {formatPercent(selectedPoint.dailyReturn, { locale: prefs.locale, digits: 2 })}
                </dd>
              </div>
              <div>
                <dt className="text-muted">Benchmark Return</dt>
                <dd className="mt-0.5 font-medium tabular-nums text-ink">
                  {formatPercent(selectedPoint.benchmarkReturn, {
                    locale: prefs.locale,
                    digits: 2,
                  })}
                </dd>
              </div>
              <div>
                <dt className="text-muted">Target Drift</dt>
                <dd className="mt-0.5 font-medium tabular-nums text-ink">
                  {formatPercent(selectedPoint.driftPct, { locale: prefs.locale, digits: 2 })}
                </dd>
              </div>
              <div>
                <dt className="text-muted">Data Status</dt>
                <dd className="mt-0.5">
                  <Badge variant={statusVariant}>{selectedPoint.provenance.status}</Badge>
                </dd>
              </div>
            </dl>

            <div className="rounded-md border border-line p-3 text-xs">
              <div className="mb-2 font-semibold text-ink">Sleeve weights (synthetic)</div>
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                <div>
                  <span className="text-muted">US Equity</span>
                  <div className="font-medium tabular-nums text-ink">
                    {formatPercent(selectedPoint.weights.equity, { locale: prefs.locale, digits: 1 })}
                  </div>
                </div>
                <div>
                  <span className="text-muted">Intl Equity</span>
                  <div className="font-medium tabular-nums text-ink">
                    {formatPercent(selectedPoint.weights.intl, { locale: prefs.locale, digits: 1 })}
                  </div>
                </div>
                <div>
                  <span className="text-muted">Bonds</span>
                  <div className="font-medium tabular-nums text-ink">
                    {formatPercent(selectedPoint.weights.bond, { locale: prefs.locale, digits: 1 })}
                  </div>
                </div>
                <div>
                  <span className="text-muted">Cash</span>
                  <div className="font-medium tabular-nums text-ink">
                    {formatPercent(selectedPoint.weights.cash, { locale: prefs.locale, digits: 1 })}
                  </div>
                </div>
              </div>
            </div>

            <div className="rounded-md border border-line bg-bg p-3 text-xs text-muted">
              <div>
                <strong className="text-ink">Source:</strong> {selectedPoint.provenance.sourceId}
              </div>
              <div>
                <strong className="text-ink">Known at:</strong> {selectedPoint.provenance.knownAt}
              </div>
              <div className="mt-1">{selectedPoint.provenance.note}</div>
            </div>

            <HistoricalModeGuard />
          </div>
        )}
      </DialogContent>
    </Dialog>
  )
}
