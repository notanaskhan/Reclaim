'use client'

import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2, ChevronDown, XCircle } from 'lucide-react'
import { cn } from '@/lib/utils'
import { priorAuthApi } from '@/lib/api'
import {
  DecisionDrawer,
  OverrideBlock,
  useOverrideRequired,
} from './DecisionDrawer'
import type {
  ActivityLineDecision,
  AIAssessment,
  AIRecommendation,
  DenialCode,
  OverrideReasonCategory,
  PriorAuthDetail,
  SubmitDecisionPayload,
} from '@/lib/types'

interface PartialApprovalFormProps {
  detail: PriorAuthDetail
  aiAssessmentId: string
  aiRecommendation: AIRecommendation | null
  aiAssessment: AIAssessment | null
  pageOpenedAt: number
  onClose: () => void
  onSuccess: () => void
}

interface LineRow {
  activity_id: string
  code: string
  description: string | null
  requested_amount: number
  decision: 'approved' | 'denied'
  approved_amount: number
  denial_code: string | null
  line_note: string
}

function buildInitialRows(detail: PriorAuthDetail, ai: AIAssessment | null): LineRow[] {
  // Prefer AI's per-activity coverage findings as the prefill seed; fall back
  // to "approve at requested amount" for each activity when AI is silent.
  const aiByActivity = new Map<string, { covered: boolean; amount: number | null; denial: string | null }>()
  const findings = ai?.reviewer_briefing?.coverage_findings ?? []
  for (const f of findings) {
    aiByActivity.set(f.activity_id, {
      covered: f.covered,
      amount: f.approved_amount_aed ? Number(f.approved_amount_aed) : null,
      denial: f.denial_codes?.[0] ?? null,
    })
  }

  return detail.activities.map((a) => {
    const requested = Number(a.net_amount_aed || 0)
    const aiHint = aiByActivity.get(a.id)
    if (aiHint) {
      return {
        activity_id: a.id,
        code: a.code,
        description: a.code_description,
        requested_amount: requested,
        decision: aiHint.covered ? 'approved' : 'denied',
        approved_amount: aiHint.covered ? (aiHint.amount ?? requested) : 0,
        denial_code: aiHint.covered ? null : aiHint.denial,
        line_note: '',
      }
    }
    return {
      activity_id: a.id,
      code: a.code,
      description: a.code_description,
      requested_amount: requested,
      decision: 'approved',
      approved_amount: requested,
      denial_code: null,
      line_note: '',
    }
  })
}

export function PartialApprovalForm({
  detail,
  aiAssessmentId,
  aiRecommendation,
  aiAssessment,
  pageOpenedAt,
  onClose,
  onSuccess,
}: PartialApprovalFormProps) {
  const queryClient = useQueryClient()
  const [rows, setRows] = useState<LineRow[]>(() => buildInitialRows(detail, aiAssessment))
  const [validityDays, setValidityDays] = useState(60)
  const [internalNote, setInternalNote] = useState('')
  const [overrideReason, setOverrideReason] = useState<OverrideReasonCategory | ''>('')
  const [overrideNote, setOverrideNote] = useState('')

  const overrideRequired = useOverrideRequired(aiRecommendation, 'partial_auth')

  const { data: denialCodes } = useQuery({
    queryKey: ['denial-codes'],
    queryFn: () => priorAuthApi.getDenialCodes(),
    staleTime: 1000 * 60 * 60,
  })

  const { mutateAsync, isPending, error } = useMutation({
    mutationFn: (payload: SubmitDecisionPayload) =>
      priorAuthApi.decide(detail.id, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['prior-auth-queue'] })
      queryClient.invalidateQueries({ queryKey: ['prior-auth', detail.id] })
      onSuccess()
    },
  })

  const totals = useMemo(() => {
    let approved = 0
    let denied = 0
    let approvedCount = 0
    let deniedCount = 0
    for (const r of rows) {
      if (r.decision === 'approved') {
        approved += r.approved_amount
        approvedCount++
      } else {
        denied += r.requested_amount
        deniedCount++
      }
    }
    return { approved, denied, approvedCount, deniedCount }
  }, [rows])

  const hasAnyDenied = totals.deniedCount > 0
  const allDeniedHaveCode = rows.every(
    (r) => r.decision !== 'denied' || (r.denial_code && r.denial_code.length > 0),
  )
  const allApprovedAmountsValid = rows.every(
    (r) => r.decision !== 'approved' || r.approved_amount >= 0,
  )
  const isValid =
    hasAnyDenied &&
    allDeniedHaveCode &&
    allApprovedAmountsValid &&
    validityDays >= 1 &&
    validityDays <= 365 &&
    (!overrideRequired || overrideReason !== '')

  function updateRow(idx: number, patch: Partial<LineRow>) {
    setRows((prev) => prev.map((r, i) => (i === idx ? { ...r, ...patch } : r)))
  }

  async function handleConfirm() {
    if (!isValid) return
    const activity_decisions: ActivityLineDecision[] = rows.map((r) => ({
      activity_id: r.activity_id,
      decision: r.decision,
      approved_amount_aed: r.decision === 'approved' ? r.approved_amount : null,
      denial_code: r.decision === 'denied' ? r.denial_code : null,
      line_note: r.line_note || null,
    }))
    await mutateAsync({
      decision: 'partial_auth',
      ai_assessment_id: aiAssessmentId,
      agreed_with_ai: !overrideRequired,
      override_reason_category: overrideRequired
        ? (overrideReason as OverrideReasonCategory)
        : undefined,
      override_note: overrideRequired && overrideNote ? overrideNote : undefined,
      activity_decisions,
      validity_days: validityDays,
      internal_note: internalNote || undefined,
      time_to_decision_seconds: Math.round((Date.now() - pageOpenedAt) / 1000),
    })
  }

  return (
    <DecisionDrawer
      open
      onClose={onClose}
      title="Partial authorisation"
      subtitle="Review each activity. Approve some, deny others with a denial code."
      aiComparison={{ aiRecommendation, reviewerDecision: 'partial_auth' }}
      onConfirm={handleConfirm}
      confirmDisabled={!isValid}
      isSubmitting={isPending}
      confirmLabel={`Issue partial authorisation`}
      confirmTone="mint"
      banner={
        <>
          {error && (
            <div className="text-xs text-red-300 bg-red-500/10 border border-red-500/20 rounded-lg px-3 py-2">
              {(error as Error).message}
            </div>
          )}
          {!hasAnyDenied && (
            <div className="text-xs text-amber-300 bg-amber-500/10 border border-amber-500/20 rounded-lg px-3 py-2">
              At least one activity must be denied to use partial authorisation. If all activities are approved, use full authorisation instead.
            </div>
          )}
        </>
      }
      overrideBlock={
        <OverrideBlock
          reason={overrideReason}
          note={overrideNote}
          onReasonChange={setOverrideReason}
          onNoteChange={setOverrideNote}
        />
      }
    >
      {/* Per-activity table */}
      <div>
        <p className="text-[10px] font-medium text-white/30 uppercase tracking-[0.1em] mb-3">
          Per-activity decisions
        </p>
        <div className="space-y-2">
          {rows.map((row, idx) => (
            <ActivityRow
              key={row.activity_id}
              row={row}
              denialCodes={denialCodes ?? []}
              onChange={(patch) => updateRow(idx, patch)}
            />
          ))}
        </div>

        {/* Totals */}
        <div className="mt-4 grid grid-cols-2 gap-2">
          <div className="rounded-lg border border-[#7BC4B8]/20 bg-[#7BC4B8]/[0.05] px-3 py-2">
            <p className="text-[10px] text-[#7BC4B8]/70 uppercase tracking-[0.1em]">
              Approved
            </p>
            <p className="font-mono text-sm text-[#7BC4B8] mt-1 tabular-nums">
              AED {totals.approved.toLocaleString()}
              <span className="text-[10px] text-white/35 ml-2">
                {totals.approvedCount} {totals.approvedCount === 1 ? 'line' : 'lines'}
              </span>
            </p>
          </div>
          <div className="rounded-lg border border-red-500/20 bg-red-500/[0.05] px-3 py-2">
            <p className="text-[10px] text-red-400/70 uppercase tracking-[0.1em]">Denied</p>
            <p className="font-mono text-sm text-red-300 mt-1 tabular-nums">
              AED {totals.denied.toLocaleString()}
              <span className="text-[10px] text-white/35 ml-2">
                {totals.deniedCount} {totals.deniedCount === 1 ? 'line' : 'lines'}
              </span>
            </p>
          </div>
        </div>
      </div>

      {/* Validity */}
      <div>
        <label className="text-[10px] font-medium text-white/30 uppercase tracking-[0.1em] block mb-2">
          Authorisation validity
        </label>
        <div className="flex items-center gap-2">
          <input
            type="number"
            min={1}
            max={365}
            value={validityDays}
            onChange={(e) => setValidityDays(Math.max(1, Math.min(365, Number(e.target.value) || 0)))}
            className="w-24 bg-white/[0.04] border border-white/[0.07] rounded-lg px-3 py-2 text-sm text-white/85 focus:outline-none focus:border-[#7BC4B8]/40 transition-colors"
          />
          <span className="text-xs text-white/45">days from today</span>
        </div>
      </div>

      {/* Internal note */}
      <div>
        <label className="text-[10px] font-medium text-white/30 uppercase tracking-[0.1em] block mb-2">
          Internal note <span className="font-normal text-white/30 normal-case">(optional)</span>
        </label>
        <textarea
          value={internalNote}
          onChange={(e) => setInternalNote(e.target.value)}
          rows={2}
          placeholder="Notes for the audit log…"
          className="w-full bg-white/[0.04] border border-white/[0.07] rounded-lg px-3 py-2 text-sm text-white/75 placeholder:text-white/25 resize-none focus:outline-none focus:border-[#7BC4B8]/40 transition-colors"
        />
      </div>
    </DecisionDrawer>
  )
}

/* ─── Per-row renderer ────────────────────────────────────────────────────── */

interface ActivityRowProps {
  row: LineRow
  denialCodes: DenialCode[]
  onChange: (patch: Partial<LineRow>) => void
}

function ActivityRow({ row, denialCodes, onChange }: ActivityRowProps) {
  const isApproved = row.decision === 'approved'
  return (
    <div
      className={cn(
        'rounded-xl border p-3 space-y-3 transition-colors',
        isApproved
          ? 'border-[#7BC4B8]/15 bg-[#7BC4B8]/[0.03]'
          : 'border-red-500/15 bg-red-500/[0.03]',
      )}
    >
      {/* Top row: code + decision toggle */}
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="font-mono text-xs text-white/80">{row.code}</p>
          {row.description && (
            <p className="text-[11px] text-white/45 mt-0.5 leading-snug">{row.description}</p>
          )}
          <p className="text-[10px] font-mono text-white/30 mt-1 tabular-nums">
            Requested AED {row.requested_amount.toLocaleString()}
          </p>
        </div>

        <div className="flex items-center gap-1 p-0.5 rounded-lg border border-white/[0.07] bg-white/[0.03] shrink-0">
          <button
            type="button"
            onClick={() => onChange({ decision: 'approved', denial_code: null })}
            className={cn(
              'inline-flex items-center gap-1 px-2.5 py-1 rounded-md text-[11px] font-medium transition-all',
              isApproved
                ? 'bg-[#7BC4B8]/15 text-[#7BC4B8]'
                : 'text-white/45 hover:text-white/70',
            )}
          >
            <CheckCircle2 size={11} />
            Approve
          </button>
          <button
            type="button"
            onClick={() => onChange({ decision: 'denied', approved_amount: 0 })}
            className={cn(
              'inline-flex items-center gap-1 px-2.5 py-1 rounded-md text-[11px] font-medium transition-all',
              !isApproved
                ? 'bg-red-500/15 text-red-300'
                : 'text-white/45 hover:text-white/70',
            )}
          >
            <XCircle size={11} />
            Deny
          </button>
        </div>
      </div>

      {/* Decision-specific inputs */}
      {isApproved ? (
        <div className="flex items-center gap-2">
          <span className="text-[10px] font-medium text-white/30 uppercase tracking-[0.1em] shrink-0">
            Approved amount
          </span>
          <input
            type="number"
            min={0}
            step={0.01}
            value={row.approved_amount}
            onChange={(e) => onChange({ approved_amount: Math.max(0, Number(e.target.value) || 0) })}
            className="w-32 bg-white/[0.04] border border-white/[0.07] rounded-md px-2 py-1.5 text-xs text-white/85 font-mono tabular-nums focus:outline-none focus:border-[#7BC4B8]/40 transition-colors"
          />
          <span className="text-[10px] text-white/35 font-mono">AED</span>
        </div>
      ) : (
        <DenialCodeSelect
          value={row.denial_code}
          onChange={(c) => onChange({ denial_code: c })}
          codes={denialCodes}
        />
      )}
    </div>
  )
}

/* ─── Compact denial-code dropdown grouped by category ───────────────────── */

interface DenialCodeSelectProps {
  value: string | null
  onChange: (code: string) => void
  codes: DenialCode[]
}

function DenialCodeSelect({ value, onChange, codes }: DenialCodeSelectProps) {
  const grouped = useMemo(() => {
    const map = new Map<string, DenialCode[]>()
    for (const c of codes) {
      if (!map.has(c.category_label)) map.set(c.category_label, [])
      map.get(c.category_label)!.push(c)
    }
    return map
  }, [codes])

  return (
    <div className="flex items-center gap-2">
      <span className="text-[10px] font-medium text-white/30 uppercase tracking-[0.1em] shrink-0">
        Denial code
      </span>
      <div className="relative flex-1">
        <select
          value={value ?? ''}
          onChange={(e) => onChange(e.target.value)}
          className="w-full appearance-none bg-white/[0.04] border border-white/[0.07] rounded-md pl-2 pr-7 py-1.5 text-xs text-white/85 font-mono focus:outline-none focus:border-red-400/40 transition-colors"
        >
          <option value="" disabled>Select…</option>
          {[...grouped.entries()].map(([cat, list]) => (
            <optgroup key={cat} label={cat}>
              {list.map((c) => (
                <option key={c.code} value={c.code}>
                  {c.code} — {c.description}
                </option>
              ))}
            </optgroup>
          ))}
        </select>
        <ChevronDown size={11} className="absolute right-2 top-1/2 -translate-y-1/2 text-white/35 pointer-events-none" />
      </div>
    </div>
  )
}
