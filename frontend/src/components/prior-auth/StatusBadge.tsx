import { cn } from '@/lib/utils'
import type { AIRecommendation, DocumentationQuality, PriorAuthStatus } from '@/lib/types'

const STATUS_CONFIG: Record<PriorAuthStatus, { label: string; className: string }> = {
  received:     { label: 'Received',      className: 'bg-blue-500/10 text-blue-400 border-blue-500/20' },
  processing:   { label: 'Processing',    className: 'bg-amber-500/10 text-amber-400 border-amber-500/20' },
  pending_info: { label: 'Pending Info',  className: 'bg-orange-500/10 text-orange-400 border-orange-500/20' },
  approved:     { label: 'Approved',      className: 'bg-[#7BC4B8]/15 text-[#7BC4B8] border-[#7BC4B8]/25' },
  partial:      { label: 'Partial Auth',  className: 'bg-teal-500/10 text-teal-400 border-teal-500/20' },
  rejected:     { label: 'Rejected',      className: 'bg-red-500/10 text-red-400 border-red-500/20' },
  cancelled:    { label: 'Cancelled',     className: 'bg-white/5 text-white/30 border-white/10' },
}

const AI_CONFIG: Record<AIRecommendation, { label: string; className: string }> = {
  full_auth:    { label: 'Full Auth',     className: 'bg-[#7BC4B8]/10 text-[#7BC4B8] border-[#7BC4B8]/20' },
  partial_auth: { label: 'Partial Auth',  className: 'bg-teal-500/10 text-teal-300 border-teal-500/20' },
  pending_info: { label: 'Pending Info',  className: 'bg-orange-500/10 text-orange-400 border-orange-500/20' },
  rejected:     { label: 'Reject',        className: 'bg-red-500/10 text-red-400 border-red-500/20' },
}

const DOC_CONFIG: Record<DocumentationQuality, { label: string; className: string }> = {
  complete:     { label: 'Complete',      className: 'text-[#7BC4B8]/80' },
  partial:      { label: 'Partial',       className: 'text-amber-400/80' },
  insufficient: { label: 'Insufficient',  className: 'text-red-400/80' },
}

export function PriorAuthStatusBadge({ status }: { status: PriorAuthStatus }) {
  const cfg = STATUS_CONFIG[status]
  return (
    <span className={cn('inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-medium border', cfg.className)}>
      {cfg.label}
    </span>
  )
}

export function AIRecommendationBadge({ recommendation }: { recommendation: AIRecommendation }) {
  const cfg = AI_CONFIG[recommendation]
  return (
    <span className={cn('inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-medium border', cfg.className)}>
      {cfg.label}
    </span>
  )
}

export function DocumentationQualityLabel({ quality }: { quality: DocumentationQuality }) {
  const cfg = DOC_CONFIG[quality]
  return (
    <span className={cn('text-[11px] font-medium', cfg.className)}>
      {cfg.label}
    </span>
  )
}
