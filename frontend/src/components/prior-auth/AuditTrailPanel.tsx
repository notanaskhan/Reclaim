'use client'

/**
 * AuditTrailPanel — vertical pipeline view of a prior-auth case lifecycle.
 *
 * Visual language inspired by the landing page's PipelineSection: a vertical
 * rail of stages with status pills and a connecting line that fills as the
 * case progresses.
 *
 * Stages are canonical (always rendered in the same order); their state is
 * derived from real audit_logs entries returned by the backend.
 */

import { useState } from 'react'
import {
  AlertTriangle,
  Brain,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  ClipboardList,
  FileSearch,
  Gavel,
  Inbox,
  MailCheck,
  ScanSearch,
  ShieldCheck,
  Stethoscope,
  Upload,
  Wallet,
  type LucideIcon,
} from 'lucide-react'
import type { AuditEntry, AuditTrail, PriorAuthStatus } from '@/lib/types'

type StageState = 'idle' | 'active' | 'done' | 'failed'

interface StageDef {
  id: string
  index: string
  name: string
  sublabel: string
  icon: LucideIcon
  /**
   * Match a live audit entry against this stage. Return the matched entry
   * (typically the latest one for this stage), or null.
   */
  match: (e: AuditEntry) => boolean
}

const STAGES: StageDef[] = [
  {
    id: 'intake',
    index: '01',
    name: 'Intake',
    sublabel: 'Request received',
    icon: Inbox,
    match: (e) => e.event_type === 'request_received',
  },
  {
    id: 'eligibility',
    index: '02',
    name: 'Eligibility',
    sublabel: 'Deterministic checks',
    icon: ShieldCheck,
    match: (e) =>
      e.event_type === 'eligibility_checked' || e.event_type === 'eligibility_failed',
  },
  {
    id: 'code',
    index: '03',
    name: 'Code Intelligence',
    sublabel: 'CPT/ICD validation',
    icon: ScanSearch,
    match: (e) => e.agent_name === 'code_intelligence',
  },
  {
    id: 'doc',
    index: '04',
    name: 'Documentation',
    sublabel: 'Completeness check',
    icon: ClipboardList,
    match: (e) => e.agent_name === 'documentation_completeness',
  },
  {
    id: 'criteria',
    index: '05',
    name: 'Criteria Retrieval',
    sublabel: 'RAG against policy',
    icon: FileSearch,
    match: (e) =>
      e.event_type === 'criteria_retrieved' ||
      e.agent_name === 'criteria_retrieval',
  },
  {
    id: 'clinical',
    index: '06',
    name: 'Clinical Reasoning',
    sublabel: 'Medical necessity',
    icon: Stethoscope,
    match: (e) => e.agent_name === 'clinical_reasoning',
  },
  {
    id: 'coverage',
    index: '07',
    name: 'Coverage',
    sublabel: 'Benefit application',
    icon: Wallet,
    match: (e) => e.agent_name === 'coverage_application',
  },
  {
    id: 'decision',
    index: '08',
    name: 'Decision',
    sublabel: 'AI recommendation',
    icon: Brain,
    match: (e) =>
      e.agent_name === 'decision_formation' ||
      (e.event_type === 'ai_assessed' && e.actor_type === 'system'),
  },
  {
    id: 'queue',
    index: '09',
    name: 'Reviewer Queue',
    sublabel: 'Awaiting human sign-off',
    icon: MailCheck,
    match: (e) => e.event_type === 'queued',
  },
  {
    id: 'reviewer',
    index: '10',
    name: 'Reviewer Decision',
    sublabel: 'Human in the loop',
    icon: Gavel,
    match: (e) =>
      e.event_type === 'reviewer_decided' ||
      e.event_type === 'override_recorded' ||
      e.event_type === 'information_requested',
  },
  {
    id: 'shafafiya',
    index: '11',
    name: 'Shafafiya Response',
    sublabel: 'Outbound delivery',
    icon: Upload,
    match: (e) =>
      e.event_type === 'shafafiya_uploaded' ||
      e.event_type === 'shafafiya_upload_skipped',
  },
]

interface ResolvedStage {
  def: StageDef
  state: StageState
  entry: AuditEntry | null
  /** Latency in ms when known (read from event_data.latency_ms). */
  latencyMs: number | null
  /** Human-readable failure reason when state==='failed'. */
  failureReason: string | null
  /** Optional denial code surfaced for failed/decision stages. */
  denialCode: string | null
}

function resolveStages(
  trail: AuditTrail | undefined,
  caseStatus: PriorAuthStatus,
): ResolvedStage[] {
  const entries = trail?.entries ?? []
  const eligibilityFailed = entries.some((e) => e.event_type === 'eligibility_failed')
  const reviewerDecided = entries.some((e) =>
    ['reviewer_decided', 'override_recorded'].includes(e.event_type),
  )

  // For each stage, find the most recent matching entry.
  const resolved: ResolvedStage[] = STAGES.map((def) => {
    const matched = [...entries].reverse().find((e) => def.match(e)) ?? null
    return {
      def,
      state: 'idle' as StageState,
      entry: matched,
      latencyMs:
        matched && typeof (matched.event_data as { latency_ms?: unknown } | null)?.latency_ms === 'number'
          ? Number((matched.event_data as { latency_ms?: number }).latency_ms)
          : null,
      failureReason: null,
      denialCode: null,
    }
  })

  // Eligibility-specific failure & denial code
  const elig = resolved.find((s) => s.def.id === 'eligibility')
  if (elig?.entry) {
    const data = (elig.entry.event_data ?? {}) as Record<string, unknown>
    const denial = typeof data.denial_code === 'string' ? data.denial_code : null
    elig.denialCode = denial
    if (eligibilityFailed) {
      const failedCheck = typeof data.failed_check === 'string' ? data.failed_check : null
      const checks = Array.isArray(data.checks) ? data.checks : []
      const offending = checks.find(
        (c): c is { passed: boolean; reason?: string; check_name?: string; denial_code?: string } =>
          typeof c === 'object' && c !== null && (c as { passed: boolean }).passed === false,
      )
      elig.state = 'failed'
      elig.failureReason =
        offending?.reason ??
        (failedCheck ? `Failed at ${failedCheck}` : 'Failed eligibility check')
    } else {
      elig.state = 'done'
    }
  }

  // Mark every stage that has a matched audit entry as done (unless already failed)
  for (const r of resolved) {
    if (r.state === 'idle' && r.entry) r.state = 'done'
  }

  // Determine current "active" stage:
  //   - If eligibility failed: nothing further runs; no active stage.
  //   - Else if a reviewer has decided: terminal; no active stage.
  //   - Else the first idle stage after the last done one.
  if (!eligibilityFailed) {
    if (caseStatus === 'processing' || caseStatus === 'received') {
      const lastDoneIdx = (() => {
        let last = -1
        resolved.forEach((r, i) => {
          if (r.state === 'done') last = i
        })
        return last
      })()
      const activeIdx = lastDoneIdx + 1
      // Only show "active" while pipeline is running and stage is upstream of reviewer
      // if reviewer hasn't decided yet
      if (activeIdx >= 0 && activeIdx < resolved.length && !reviewerDecided) {
        // Stop at "reviewer" stage when status is processing — pipeline ends here
        const stopAt = resolved.findIndex((r) => r.def.id === 'reviewer')
        if (activeIdx <= stopAt) resolved[activeIdx].state = 'active'
      }
    }
  }

  return resolved
}

/* ─── primitives ──────────────────────────────────────────────────────────── */

function StatusPill({ state }: { state: StageState }) {
  const tones: Record<StageState, string> = {
    done:   'bg-[#7BC4B8]/12 text-[#7BC4B8] border-[#7BC4B8]/30',
    active: 'bg-[#7BC4B8]/15 text-[#7BC4B8] border-[#7BC4B8]/40',
    failed: 'bg-red-500/12 text-red-400 border-red-500/30',
    idle:   'bg-white/[0.04] text-white/45 border-white/[0.08]',
  }
  const labels: Record<StageState, string> = {
    done:   'Complete',
    active: 'Running',
    failed: 'Failed',
    idle:   'Pending',
  }
  return (
    <span className={`inline-flex items-center gap-1.5 text-[10.5px] font-medium tracking-tight border px-1.5 py-0.5 rounded-full ${tones[state]}`}>
      {state === 'active' && <span className="w-1.5 h-1.5 rounded-full bg-[#7BC4B8] pulse-mint" />}
      {state === 'failed' && <AlertTriangle size={10} />}
      {labels[state]}
    </span>
  )
}

function formatTime(iso: string | undefined) {
  if (!iso) return null
  try {
    const d = new Date(iso)
    return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })
  } catch {
    return iso
  }
}

function StageRow({ stage }: { stage: ResolvedStage }) {
  const [expanded, setExpanded] = useState(false)
  const Icon = stage.def.icon
  const dim = stage.state === 'idle'
  const hasDetail = !!stage.entry || !!stage.failureReason

  return (
    <li className="relative flex items-start gap-4 py-3">
      {/* Dot */}
      <div className="relative shrink-0 w-[34px] flex items-start justify-center pt-1">
        <span
          className={`relative inline-flex items-center justify-center w-4 h-4 rounded-full transition-all duration-300 ${
            stage.state === 'done'
              ? 'bg-[#7BC4B8] border border-[#7BC4B8] shadow-[0_0_0_4px_rgba(123,196,184,0.10)]'
              : stage.state === 'active'
              ? 'bg-[#7BC4B8] border border-[#7BC4B8] shadow-[0_0_0_5px_rgba(123,196,184,0.18)]'
              : stage.state === 'failed'
              ? 'bg-red-400 border border-red-400 shadow-[0_0_0_4px_rgba(248,113,113,0.18)]'
              : 'bg-[#0E1A18] border border-white/15'
          }`}
        >
          {stage.state === 'done' && (
            <CheckCircle2 size={9} className="text-[#0E1A18]" strokeWidth={2.6} />
          )}
          {stage.state === 'failed' && (
            <AlertTriangle size={9} className="text-[#0E1A18]" strokeWidth={2.6} />
          )}
          {stage.state === 'active' && (
            <span className="absolute inset-0 rounded-full bg-[#7BC4B8] opacity-60 animate-ping" />
          )}
        </span>
      </div>

      {/* Body */}
      <div className="flex-1 min-w-0 pb-1">
        <div className="flex items-baseline gap-2">
          <span className="font-mono text-[10.5px] text-white/30 tabular-nums">{stage.def.index}</span>
          <Icon size={11} className={dim ? 'text-white/30' : 'text-white/55'} />
          <h4 className={`font-display font-light text-[14px] leading-none ${dim ? 'text-white/55' : 'text-white/95'}`}>
            {stage.def.name}
          </h4>
        </div>
        <p className={`text-[11.5px] mt-1.5 ${dim ? 'text-white/35' : 'text-white/55'}`}>
          {stage.def.sublabel}
        </p>

        {/* Failure reason (always inline, not collapsed) */}
        {stage.state === 'failed' && stage.failureReason && (
          <div className="mt-2 px-3 py-2 rounded-lg bg-red-500/[0.06] border border-red-500/15">
            <p className="text-xs text-red-400/90 leading-snug">{stage.failureReason}</p>
            {stage.denialCode && (
              <span className="inline-block mt-2 text-[10px] font-mono bg-red-500/10 text-red-400 border border-red-500/20 px-1.5 py-0.5 rounded">
                {stage.denialCode}
              </span>
            )}
          </div>
        )}

        {/* Status row */}
        <div className="flex items-center gap-2 mt-2 flex-wrap">
          <StatusPill state={stage.state} />
          {stage.latencyMs !== null && (
            <span className="font-mono text-[10px] text-white/35 tabular-nums">
              {(stage.latencyMs / 1000).toFixed(2)}s
            </span>
          )}
          {stage.entry?.occurred_at && (
            <span className="font-mono text-[10px] text-white/30 tabular-nums">
              {formatTime(stage.entry.occurred_at)}
            </span>
          )}
          {hasDetail && stage.entry && (
            <button
              onClick={() => setExpanded((v) => !v)}
              className="ml-auto inline-flex items-center gap-1 text-[10px] text-white/35 hover:text-white/65 transition-colors"
            >
              {expanded ? 'Hide' : 'Detail'}
              {expanded ? <ChevronUp size={10} /> : <ChevronDown size={10} />}
            </button>
          )}
        </div>

        {/* Expanded detail */}
        {expanded && stage.entry && (
          <div className="mt-2 px-3 py-2 rounded-lg bg-white/[0.03] border border-white/[0.06]">
            <pre className="text-[10.5px] font-mono text-white/55 leading-relaxed whitespace-pre-wrap break-all">
              {JSON.stringify(stage.entry.event_data ?? {}, null, 2)}
            </pre>
          </div>
        )}
      </div>
    </li>
  )
}

/* ─── component ───────────────────────────────────────────────────────────── */

interface AuditTrailPanelProps {
  trail: AuditTrail | undefined
  caseStatus: PriorAuthStatus
  isLoading?: boolean
}

export function AuditTrailPanel({ trail, caseStatus, isLoading }: AuditTrailPanelProps) {
  const stages = resolveStages(trail, caseStatus)
  const doneCount = stages.filter((s) => s.state === 'done').length
  const failed = stages.find((s) => s.state === 'failed')
  const activeIdx = stages.findIndex((s) => s.state === 'active')

  // Connector progress (0..1)
  const lastIdx = stages.length - 1
  let progress = 0
  if (failed) {
    progress = stages.indexOf(failed) / lastIdx
  } else if (activeIdx >= 0) {
    progress = (activeIdx) / lastIdx
  } else {
    progress = doneCount / lastIdx
  }
  progress = Math.min(1, Math.max(0, progress))

  return (
    <div className="relative rounded-2xl border border-white/[0.07] bg-white/[0.02] overflow-hidden">
      {/* Header */}
      <div className="px-5 py-4 border-b border-white/[0.06] flex items-center justify-between">
        <div>
          <p className="text-[10px] font-medium text-white/30 uppercase tracking-[0.16em]">Pipeline trace</p>
          <p className="font-display font-light text-[15px] text-white/85 mt-1">
            {failed ? 'Halted at eligibility' :
              activeIdx >= 0 ? 'Pipeline running' :
              caseStatus === 'received' ? 'Awaiting processing' :
              'Pipeline complete'}
          </p>
        </div>
        <div className="text-right">
          <p className="font-mono text-[10px] text-white/35 tabular-nums">
            {doneCount}/{stages.length} steps
          </p>
          {trail && (
            <p className="font-mono text-[10px] text-white/25 tabular-nums mt-0.5">
              {trail.total_entries} events
            </p>
          )}
        </div>
      </div>

      {/* Rail */}
      <div className="relative px-5 py-6">
        {/* track */}
        <div className="absolute left-[34px] top-8 bottom-8 w-px bg-white/[0.07]" />
        {/* fill */}
        <div
          className={`absolute left-[34px] top-8 w-px transition-all duration-500 ${
            failed
              ? 'bg-gradient-to-b from-[#7BC4B8]/70 via-[#7BC4B8]/40 to-red-400/70'
              : 'bg-gradient-to-b from-[#7BC4B8]/80 to-[#7BC4B8]/40'
          }`}
          style={{ height: `calc((100% - 64px) * ${progress})` }}
        />

        <ul className="relative space-y-1">
          {stages.map((s) => (
            <StageRow key={s.def.id} stage={s} />
          ))}
        </ul>
      </div>

      {/* Footer with loading hint */}
      {isLoading && !trail && (
        <div className="px-5 py-3 border-t border-white/[0.06] text-[11px] text-white/40">
          Loading audit trail…
        </div>
      )}
    </div>
  )
}
