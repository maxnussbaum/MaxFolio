import * as React from 'react'
import { cva, type VariantProps } from 'class-variance-authority'
import { cn } from '../../lib/utils'

export const badgeVariants = cva(
  'inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-semibold leading-tight',
  {
    variants: {
      variant: {
        neutral: 'border-line bg-panel-muted text-ink',
        accent: 'border-accent bg-panel text-accent',
        danger: 'border-danger bg-danger-bg text-danger font-bold',
        warning: 'border-warn bg-panel text-warn',
        outline: 'border-line bg-transparent text-muted',
      },
    },
    defaultVariants: {
      variant: 'neutral',
    },
  },
)

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />
}
