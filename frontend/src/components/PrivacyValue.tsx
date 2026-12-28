import { PRIVACY_MASK_TOKEN } from '../domain/format'
import { usePreferences } from './PreferencesProvider'

export interface PrivacyValueProps {
  children: string
  masked?: boolean
  className?: string
}

export function PrivacyValue({ children, masked, className }: PrivacyValueProps) {
  const { prefs } = usePreferences()
  const isMasked = masked ?? prefs.privacyMask
  if (isMasked) {
    return (
      <span className={className} aria-label="Hidden value">
        {PRIVACY_MASK_TOKEN}
      </span>
    )
  }
  return <span className={className}>{children}</span>
}
