import { cn } from '@/lib/utils'

const STATUS_STYLES: Record<string, string> = {
  approved:     'bg-[#7BC4B8]/12 text-[#7BC4B8] border-[#7BC4B8]/25',
  flagged_isl:  'bg-red-500/12 text-red-400 border-red-500/25',
  denied:       'bg-red-500/12 text-red-400 border-red-500/25',
  rejected:     'bg-red-600/15 text-red-400 border-red-600/25',
  pended:       'bg-white/[0.08] text-white/50 border-white/[0.12]',
  received:     'bg-blue-500/12 text-blue-400 border-blue-500/25',
  validating:   'bg-blue-500/12 text-blue-400 border-blue-500/25',
  compliant:    'bg-[#7BC4B8]/12 text-[#7BC4B8] border-[#7BC4B8]/25',
  adjudicating: 'bg-violet-500/12 text-violet-400 border-violet-500/25',
}

const STATUS_DOTS: Record<string, string> = {
  approved:     'bg-[#7BC4B8]',
  flagged_isl:  'bg-red-400',
  denied:       'bg-red-400',
  rejected:     'bg-red-500',
  pended:       'bg-white/40',
  received:     'bg-blue-400',
  validating:   'bg-blue-400',
  compliant:    'bg-[#7BC4B8]',
  adjudicating: 'bg-violet-400',
}

const STATUS_LABELS: Record<string, string> = {
  approved:     'Approved',
  flagged_isl:  'ISL Flagged',
  denied:       'Denied',
  rejected:     'Rejected',
  pended:       'Pended',
  received:     'Received',
  validating:   'Validating',
  compliant:    'Compliant',
  adjudicating: 'Adjudicating',
}

interface ClaimStatusBadgeProps {
  status: string
  size?: 'sm' | 'md'
}

export function ClaimStatusBadge({ status, size = 'md' }: ClaimStatusBadgeProps) {
  const styleKey = status.toLowerCase()
  const styles = STATUS_STYLES[styleKey] ?? 'bg-white/[0.08] text-white/50 border-white/[0.12]'
  const dot    = STATUS_DOTS[styleKey]   ?? 'bg-white/40'
  const label  = STATUS_LABELS[styleKey] ?? status

  return (
    <span className={cn(
      'inline-flex items-center gap-1.5 rounded-full border font-medium',
      size === 'sm' ? 'text-xs px-2 py-0.5' : 'text-xs px-2.5 py-1',
      styles,
    )}>
      <span className={cn('rounded-full shrink-0', dot, size === 'sm' ? 'w-1.5 h-1.5' : 'w-2 h-2')} />
      {label}
    </span>
  )
}
