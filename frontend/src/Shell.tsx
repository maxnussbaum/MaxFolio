import * as React from 'react'
import { Eye, EyeOff, Search } from 'lucide-react'
import { Breadcrumbs, type BreadcrumbItem } from './components/Breadcrumbs'
import { CommandPalette } from './components/CommandPalette'
import { PreferencesProvider, usePreferences } from './components/PreferencesProvider'
import { SkipLink } from './components/SkipLink'
import { Button, NativeSelect, Switch, TooltipProvider } from './components/ui'
import type { Theme } from './domain/preferences'
import type { CommandItem } from './domain/search'
import { AccountsPanel } from './AccountsPanel'
import { InvestingPanel } from './InvestingPanel'
import { MarketsPanel } from './MarketsPanel'
import { OperationsPanel } from './OperationsPanel'
import { OverviewPanel } from './OverviewPanel'
import { PortfolioPanel } from './PortfolioPanel'
import { SettingsPanel } from './SettingsPanel'
import './style.css'

const modules = [
  'Overview',
  'Portfolio',
  'Accounts',
  'Investing',
  'Risk',
  'Taxes',
  'Goals',
  'Research',
  'Markets',
  'Operations',
  'Reports',
  'Settings',
] as const

type ActiveView = 'home' | 'portfolio' | 'accounts' | 'investing' | 'markets' | 'operations' | 'settings'

function ShellInner({ status }: { status: string }) {
  const { prefs, setTheme, setDensity, togglePrivacyMask, resetPreferences } = usePreferences()
  const [activeView, setActiveView] = React.useState<ActiveView>('home')
  const [paletteOpen, setPaletteOpen] = React.useState(false)

  React.useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        setPaletteOpen((prev) => !prev)
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [])

  const commands = React.useMemo<CommandItem[]>(
    () => [
      { id: 'nav-overview', label: 'Go to Overview', group: 'Navigation', keywords: ['home', 'summary', 'fixtures'], disabled: false },
      { id: 'nav-portfolio', label: 'Go to Portfolio', group: 'Navigation', keywords: ['allocation', 'templates', 'three-fund', 'roles'], disabled: false },
      { id: 'nav-accounts', label: 'Go to Accounts', group: 'Navigation', keywords: ['onboarding', 'import', 'readonly', 'owners'], disabled: false },
      { id: 'nav-investing', label: 'Go to Investing', group: 'Navigation', keywords: ['deposits', 'cash', 'scheduled runs'], disabled: false },
      { id: 'nav-markets', label: 'Go to Markets', group: 'Navigation', keywords: ['prices', 'holdings', 'macro'], disabled: false },
      { id: 'nav-operations', label: 'Go to Operations', group: 'Navigation', keywords: ['incidents', 'diagnostics', 'stop'], disabled: false },
      { id: 'nav-settings', label: 'Go to Settings', group: 'Navigation', keywords: ['security', 'auth', 'lockdown', 'sessions', 'vault'], disabled: false },
      { id: 'theme-system', label: 'Theme: System', group: 'Appearance', keywords: ['auto', 'appearance'], disabled: false },
      { id: 'theme-light', label: 'Theme: Light', group: 'Appearance', keywords: ['day', 'appearance'], disabled: false },
      { id: 'theme-dark', label: 'Theme: Dark', group: 'Appearance', keywords: ['night', 'appearance'], disabled: false },
      { id: 'theme-contrast', label: 'Theme: High contrast', group: 'Appearance', keywords: ['a11y', 'accessibility'], disabled: false },
      {
        id: 'density-toggle',
        label: prefs.density === 'consumer' ? 'Switch to Professional density' : 'Switch to Consumer density',
        group: 'Appearance',
        keywords: ['compact', 'comfortable', 'spacing'],
        disabled: false,
      },
      {
        id: 'privacy-toggle',
        label: prefs.privacyMask ? 'Disable Privacy Mask' : 'Enable Privacy Mask',
        group: 'Privacy',
        keywords: ['hide', 'mask', 'redact', 'balance'],
        disabled: false,
      },
      {
        id: 'prefs-reset',
        label: 'Reset UI preferences',
        group: 'Actions',
        keywords: ['defaults', 'clear'],
        disabled: false,
      },
    ],
    [prefs.density, prefs.privacyMask],
  )

  const handleCommandSelect = React.useCallback(
    (id: string) => {
      switch (id) {
        case 'nav-overview':
          setActiveView('home')
          break
        case 'nav-portfolio':
          setActiveView('portfolio')
          break
        case 'nav-accounts':
          setActiveView('accounts')
          break
        case 'nav-investing':
          setActiveView('investing')
          break
        case 'nav-markets':
          setActiveView('markets')
          break
        case 'nav-operations':
          setActiveView('operations')
          break
        case 'nav-settings':
          setActiveView('settings')
          break
        case 'theme-system':
          setTheme('system')
          break
        case 'theme-light':
          setTheme('light')
          break
        case 'theme-dark':
          setTheme('dark')
          break
        case 'theme-contrast':
          setTheme('contrast')
          break
        case 'density-toggle':
          setDensity(prefs.density === 'consumer' ? 'professional' : 'consumer')
          break
        case 'privacy-toggle':
          togglePrivacyMask()
          break
        case 'prefs-reset':
          resetPreferences()
          break
        default:
          break
      }
    },
    [prefs.density, resetPreferences, setDensity, setTheme, togglePrivacyMask],
  )

  const viewLabel =
    activeView === 'operations'
      ? 'Operations'
      : activeView === 'portfolio'
        ? 'Portfolio'
        : activeView === 'accounts'
          ? 'Accounts'
            : activeView === 'investing'
              ? 'Investing'
          : activeView === 'markets'
            ? 'Markets'
            : activeView === 'settings'
              ? 'Settings'
              : 'Overview'
  const breadcrumbs: BreadcrumbItem[] =
    activeView === 'home'
      ? [{ label: 'Maxfolio' }, { label: 'Overview' }]
      : [{ label: 'Maxfolio', onClick: () => setActiveView('home') }, { label: viewLabel }]

  return (
    <div
      className="app"
      data-theme={prefs.theme}
      data-density={prefs.density}
      data-privacy={prefs.privacyMask ? 'masked' : 'visible'}
    >
      <SkipLink targetId="main-content" />
      <aside className="mf-sidebar">
        <strong className="mf-brand">
          <svg width="32" height="32" viewBox="0 0 32 32" aria-hidden="true">
            <rect width="32" height="32" rx="8" fill="currentColor" />
            <path d="M6 23V9l10 11L26 9v14" fill="none" stroke="var(--panel)" strokeWidth="3" />
          </svg>
          Maxfolio
        </strong>
        <span className="mf-eyebrow">Workspaces</span>
        <nav aria-label="Workspaces" className="mf-nav">
          {modules.map((name, i) => {
            const isOverview = name === 'Overview'
            const isPortfolio = name === 'Portfolio'
            const isAccounts = name === 'Accounts'
            const isInvesting = name === 'Investing'
            const isOps = name === 'Operations'
            const isMarkets = name === 'Markets'
            const isSettings = name === 'Settings'
            const enabled =
              isOverview || isPortfolio || isAccounts || isInvesting || isOps || isMarkets || isSettings
            const targetView: ActiveView = isOps
              ? 'operations'
              : isPortfolio
                ? 'portfolio'
                : isAccounts
                  ? 'accounts'
                : isInvesting
                  ? 'investing'
                  : isMarkets
                    ? 'markets'
                    : isSettings
                      ? 'settings'
                      : 'home'
            return (
              <button
                key={name}
                type="button"
                className="mf-nav-btn"
                disabled={!enabled}
                aria-current={enabled && activeView === targetView ? 'page' : undefined}
                onClick={enabled ? () => setActiveView(targetView) : undefined}
              >
                <span>{String(i + 1).padStart(2, '0')}</span>
                {name}
              </button>
            )
          })}
        </nav>
      </aside>
      <main id="main-content" tabIndex={-1} className="mf-main">
        <header className="mf-header">
          <div className="flex flex-col gap-1">
            <span className="text-xs text-muted">Local workspace</span>
            <Breadcrumbs items={breadcrumbs} />
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <Button
              size="sm"
              variant="outline"
              aria-label="Open command palette"
              onClick={() => setPaletteOpen(true)}
            >
              <Search className="h-3.5 w-3.5" aria-hidden="true" />
              Search
              <kbd className="rounded border border-line bg-bg px-1 py-0.5 text-[11px] text-muted">
                Ctrl+K
              </kbd>
            </Button>
            <label className="inline-flex items-center gap-2 text-xs text-muted">
              <Switch
                aria-label="Compact density"
                checked={prefs.density === 'professional'}
                onCheckedChange={(checked) => setDensity(checked ? 'professional' : 'consumer')}
              />
              <span>Compact</span>
            </label>
            <label className="inline-flex items-center gap-2 text-xs text-muted">
              <Switch
                aria-label="Privacy mask"
                checked={prefs.privacyMask}
                onCheckedChange={togglePrivacyMask}
              />
              <span className="inline-flex items-center gap-1">
                {prefs.privacyMask ? (
                  <EyeOff className="h-3.5 w-3.5" aria-hidden="true" />
                ) : (
                  <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                )}
                Mask
              </span>
            </label>
            <NativeSelect
              aria-label="Appearance"
              value={prefs.theme}
              onChange={(event) => setTheme(event.target.value as Theme)}
            >
              <option value="system">System</option>
              <option value="light">Light</option>
              <option value="dark">Dark</option>
              <option value="contrast">High contrast</option>
            </NativeSelect>
          </div>
        </header>
        {activeView === 'operations' ? (
          <OperationsPanel />
        ) : activeView === 'portfolio' ? (
          <PortfolioPanel />
        ) : activeView === 'accounts' ? (
          <AccountsPanel />
        ) : activeView === 'investing' ? (
          <InvestingPanel />
        ) : activeView === 'markets' ? (
          <MarketsPanel />
        ) : activeView === 'settings' ? (
          <SettingsPanel />
        ) : (
          <OverviewPanel />
        )}
        <footer className="mf-footer">
          <span role="status">{status}</span>
          <b>Trading disabled</b>
        </footer>
      </main>
      <CommandPalette
        open={paletteOpen}
        onOpenChange={setPaletteOpen}
        items={commands}
        onSelect={handleCommandSelect}
      />
    </div>
  )
}

export function Shell({ status }: { status: string }) {
  return (
    <PreferencesProvider>
      <TooltipProvider delayDuration={150}>
        <ShellInner status={status} />
      </TooltipProvider>
    </PreferencesProvider>
  )
}
