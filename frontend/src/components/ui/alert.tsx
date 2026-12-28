import * as React from 'react'
import { cva, type VariantProps } from 'class-variance-authority'
import { cn } from '../../lib/utils'

export const alertVariants = cva(
  'rounded-lg border px-3.5 py-2.5 text-sm leading-relaxed',
  {
    variants: {
      variant: {
        info: 'border-line bg-panel-muted text-ink',
        success: 'border-accent bg-panel text-accent',
        warning: 'border-warn bg-panel text-warn',
        danger: 'border-danger bg-danger-bg text-danger',
      },
    },
    defaultVariants: {
      variant: 'info',
    },
  },
)

export interface AlertProps
  extends React.HTMLAttributes<HTMLDivElement>,
    VariantProps<typeof alertVariants> {}

export function Alert({ className, variant, role, ...props }: AlertProps) {
  const computedRole = role ?? (variant === 'danger' || variant === 'warning' ? 'alert' : 'status')
  return (
    <div
      role={computedRole}
      className={cn(alertVariants({ variant }), className)}
      {...props}
    />
  )
}
