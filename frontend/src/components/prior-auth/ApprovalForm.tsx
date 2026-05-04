'use client'

import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { CheckCircle2 } from 'lucide-react'
import { priorAuthApi } from '@/lib/api'
import {
  DecisionDrawer,
  OverrideBlock,
  useOverrideRequired,
} from './DecisionDrawer'
import type {
  ActivityLine,
  ActivityLineDecision,
  AIRecommendation,
  OverrideReasonCategory,
  PriorAuthDetail,
  SubmitDecisionPayload,
} from '@/lib/types'

interface ApprovalFormProps {
  detail: PriorAuthDetail
  aiAssessmentId: string
  aiRecommendation: AIRecommendation | null
  pageOpenedAt: number
  onClose: () => void
  onSuccess: () => void
}

export function ApprovalForm({
  detail,
  aiAssessmentId,
  aiRecommendation,
  pageOpenedAt,
  onClose,
  onSuccess,
}: ApprovalFormProps) {
  const queryClient = useQueryClient()
  const [validityDays, setValidityDays] = useState(60)
  const [internalNote, setInternalNote] = useState('')
  const [overrideReason, setOverrideReason] = useState<OverrideReasonCategory | ''>('')
  const [overrideNote, setOverrideNote] = useState('')

  const overrideRequired = useOverrideRequired(aiRecommendation, 'full_auth')

  const totalRequested = detail.activities.reduce(
    (sum, a) => sum + Number(a.net_amount_aed || 0),
    0,
  )

  const { mutateAsync, isPending, error } = useMutation({
    mutationFn: (payload: SubmitDecisionPayload) =>
      priorAuthApi.decide(detail.id, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['prior-auth-queue'] })
      queryClient.invalidateQueries({ queryKey: ['prior-auth', detail.id] })
      onSuccess()
    },
  })

  const isValid =
    validityDays >= 1 &&
    validityDays <= 365 &&
    (!overrideRequired || overrideReason !== '')

  async function handleConfirm() {
    if (!isValid) return
    const activityDecisions: ActivityLineDecision[] = detail.activities.map((a) => ({
      activity_id: a.id,
      decision: 'approved',
      approved_amount_aed: Number(a.net_amount_aed || 0),
    }))
    await mutateAsync({
      decision: 'full_auth',
      ai_assessment_id: aiAssessmentId,
      agreed_with_ai: !overrideRequired,
      override_reason_category: overrideRequired
        ? (overrideReason as OverrideReasonCategory)
        : undefined,
      override_note: overrideRequired && overrideNote ? overrideNote : undefined,
      activity_decisions: activityDecisions,
      validity_days: validityDays,
      internal_note: internalNote || undefined,
      time_to_decision_seconds: Math.round((Date.now() - pageOpenedAt) / 1000),
    })
  }

  return (
    <DecisionDrawer
      open
      onClose={onClose}
      title="Approve full authorisation"
      subtitle={`Issuing an authorisation record for all ${detail.activities.length} requested ${detail.activities.length === 1 ? 'activity' : 'activities'}`}
      aiComparison={{ aiRecommendation, reviewerDecision: 'full_auth' }}
      onConfirm={handleConfirm}
      confirmDisabled={!isValid}
      isSubmitting={isPending}
      confirmLabel="Issue authorisation"
      confirmTone="mint"
      banner={
        error && (
          <div className="text-xs text-red-300 bg-red-500/10 border border-red-500/20 rounded-lg px-3 py-2">
            {(error as Error).message}
          </div>
        )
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
      {/* Activities review */}
      <div>
        <p className="text-[10px] font-medium text-white/30 uppercase tracking-[0.1em] mb-3">
          Activities to approve
        </p>
        <div className="rounded-xl border border-white/[0.07] bg-white/[0.02] divide-y divide-white/[0.05]">
          {detail.activities.map((act: ActivityLine) => (
            <div key={act.id} className="flex items-start justify-between gap-3 px-4 py-3">
              <div className="flex items-start gap-2 min-w-0">
                <CheckCircle2 size={13} className="text-[#7BC4B8] shrink-0 mt-0.5" />
                <div className="min-w-0">
                  <p className="font-mono text-xs text-white/75">{act.code}</p>
                  {act.code_description && (
                    <p className="text-[11px] text-white/45 mt-0.5 leading-snug">
                      {act.code_description}
                    </p>
                  )}
                </div>
              </div>
              <span className="font-mono text-xs text-white/75 shrink-0 tabular-nums">
                AED {Number(act.net_amount_aed || 0).toLocaleString()}
              </span>
            </div>
          ))}
          <div className="flex items-center justify-between px-4 py-3 bg-[#7BC4B8]/[0.05]">
            <span className="text-[11px] font-medium text-white/55">Total approved</span>
            <span className="font-mono text-sm font-medium text-[#7BC4B8] tabular-nums">
              AED {totalRequested.toLocaleString()}
            </span>
          </div>
        </div>
      </div>

      {/* Validity period */}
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
          {validityDays === 60 && (
            <span className="text-[10px] font-mono text-white/30 bg-white/[0.04] px-2 py-0.5 rounded">
              Shafafiya default
            </span>
          )}
        </div>
      </div>

      {/* Internal note */}
      <div>
        <label className="text-[10px] font-medium text-white/30 uppercase tracking-[0.1em] block mb-2">
          Internal note <span className="font-normal text-white/30 normal-case">(optional, not sent to provider)</span>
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
