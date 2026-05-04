'use client'

import { useRouter } from 'next/navigation'
import { AlertTriangle, ArrowUpRight, Clock, MessageSquare } from 'lucide-react'
import { cn } from '@/lib/utils'
import { PriorAuthStatusBadge, AIRecommendationBadge, DocumentationQualityLabel } from './StatusBadge'
import { ENCOUNTER_LABELS } from '@/lib/types'
import type { PriorAuthListItem } from '@/lib/types'

function SlaDisplay({ deadline }: { deadline: string | null }) {
  if (!deadline) {
    return <span className="text-xs text-white/25">—</span>
  }
  const now = Date.now()
  const ms = new Date(deadline).getTime() - now
  const hours = ms / 3_600_000

  if (ms <= 0) {
    return <span className="text-xs font-medium text-red-400">Overdue</span>
  }
  if (hours < 2) {
    return (
      <span className="inline-flex items-center gap-1 text-xs font-medium text-red-400">
        <Clock size={11} />
        {Math.ceil(hours * 60)}m
      </span>
    )
  }
  if (hours < 8) {
    return (
      <span className="inline-flex items-center gap-1 text-xs font-medium text-amber-400">
        <Clock size={11} />
        {Math.floor(hours)}h {Math.round((hours % 1) * 60)}m
      </span>
    )
  }
  return (
    <span className="text-xs text-white/35">
      {Math.floor(hours)}h
    </span>
  )
}

function SkeletonRow() {
  return (
    <tr>
      {Array.from({ length: 8 }).map((_, i) => (
        <td key={i} className="px-4 py-3.5">
          <div className="h-3.5 bg-white/[0.06] rounded animate-pulse" style={{ width: `${50 + (i % 4) * 15}%` }} />
        </td>
      ))}
    </tr>
  )
}

function TableHead() {
  return (
    <thead>
      <tr className="border-b border-white/[0.06] bg-white/[0.03]">
        {['Patient', 'Payer', 'Procedure', 'Diagnosis', 'Encounter', 'AI Rec.', 'Documentation', 'SLA', ''].map((col, i) => (
          <th key={i} className={cn(
            'px-4 py-3 text-[10px] font-medium text-white/30 uppercase tracking-[0.1em] whitespace-nowrap text-left',
          )}>
            {col}
          </th>
        ))}
      </tr>
    </thead>
  )
}

interface QueueTableProps {
  items: PriorAuthListItem[]
  loading?: boolean
}

export function QueueTable({ items, loading }: QueueTableProps) {
  const router = useRouter()

  if (loading) {
    return (
      <div className="rounded-xl border border-white/[0.07] bg-white/[0.03] overflow-hidden">
        <table className="w-full text-sm">
          <TableHead />
          <tbody>
            {Array.from({ length: 8 }).map((_, i) => <SkeletonRow key={i} />)}
          </tbody>
        </table>
      </div>
    )
  }

  if (items.length === 0) {
    return (
      <div className="rounded-xl border border-white/[0.07] bg-white/[0.03] flex flex-col items-center justify-center py-20">
        <div className="w-12 h-12 rounded-xl bg-white/[0.06] flex items-center justify-center mb-4">
          <MessageSquare size={18} className="text-white/30" />
        </div>
        <p className="font-display font-extralight text-lg text-white/70" style={{ letterSpacing: '-0.01em' }}>
          Queue is empty
        </p>
        <p className="text-white/35 text-sm mt-1">No prior authorisation requests match the current filter.</p>
      </div>
    )
  }

  return (
    <div className="rounded-xl border border-white/[0.07] bg-white/[0.03] overflow-hidden">
      <table className="w-full text-sm">
        <TableHead />
        <tbody className="divide-y divide-white/[0.05]">
          {items.map((item) => (
            <tr
              key={item.id}
              onClick={() => router.push(`/queue/${item.id}`)}
              className={cn(
                'cursor-pointer hover:bg-white/[0.04] group transition-colors relative',
                item.is_complaint && 'border-l-2 border-amber-500/60',
              )}
            >
              <td className="px-4 py-3.5">
                <div className="flex items-center gap-2">
                  {item.is_complaint && (
                    <AlertTriangle size={11} className="text-amber-400 shrink-0" />
                  )}
                  <div>
                    <p className="text-white/80 font-medium">{item.member_name ?? '—'}</p>
                    <p className="text-[11px] text-white/35 font-mono mt-0.5">{item.member_id ?? '—'}</p>
                  </div>
                </div>
              </td>
              <td className="px-4 py-3.5">
                <p className="text-white/60 text-xs">{item.payer_name ?? item.payer_id ?? '—'}</p>
              </td>
              <td className="px-4 py-3.5">
                <p className="font-mono text-xs text-white/75">{item.primary_procedure_code ?? '—'}</p>
                <p className="text-[11px] text-white/35 mt-0.5 max-w-[160px] truncate">{item.primary_procedure_description ?? ''}</p>
              </td>
              <td className="px-4 py-3.5">
                <p className="font-mono text-xs text-white/75">{item.primary_diagnosis_code ?? '—'}</p>
                <p className="text-[11px] text-white/35 mt-0.5 max-w-[160px] truncate">{item.primary_diagnosis_description ?? ''}</p>
              </td>
              <td className="px-4 py-3.5">
                <span className="text-xs text-white/45">
                  {item.encounter_type != null
                    ? (ENCOUNTER_LABELS[item.encounter_type] ?? item.encounter_type)
                    : '—'}
                </span>
              </td>
              <td className="px-4 py-3.5">
                {item.ai_recommendation
                  ? <AIRecommendationBadge recommendation={item.ai_recommendation} />
                  : <span className="text-xs text-white/25">—</span>}
              </td>
              <td className="px-4 py-3.5">
                {item.documentation_quality
                  ? <DocumentationQualityLabel quality={item.documentation_quality} />
                  : <span className="text-xs text-white/25">—</span>}
              </td>
              <td className="px-4 py-3.5">
                <SlaDisplay deadline={item.sla_deadline} />
              </td>
              <td className="px-3 py-3.5">
                <ArrowUpRight size={13} className="text-white/20 opacity-0 group-hover:opacity-100 transition-opacity" />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
