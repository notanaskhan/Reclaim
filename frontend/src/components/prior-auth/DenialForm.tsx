'use client'

import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, ChevronDown } from 'lucide-react'
import { cn } from '@/lib/utils'
import { priorAuthApi } from '@/lib/api'
import {
  DecisionDrawer,
  OverrideBlock,
  useOverrideRequired,
} from './DecisionDrawer'
import type {
  AIAssessment,
  AIRecommendation,
  DenialCode,
  OverrideReasonCategory,
  PriorAuthDetail,
  SubmitDecisionPayload,
} from '@/lib/types'

interface DenialFormProps {
  detail: PriorAuthDetail
  aiAssessmentId: string
  aiRecommendation: AIRecommendation | null
  aiAssessment: AIAssessment | null
  pageOpenedAt: number
  onClose: () => void
  onSuccess: () => void
}

export function DenialForm({
  detail,
  aiAssessmentId,
  aiRecommendation,
  aiAssessment,
  pageOpenedAt,
  onClose,
  onSuccess,
}: DenialFormProps) {
  const queryClient = useQueryClient()

  const aiSuggested = aiAssessment?.reviewer_briefing?.primary_denial_codes ?? []
  const [denialCode, setDenialCode] = useState<string>(aiSuggested[0] ?? '')
  const [clinicalRationale, setClinicalRationale] = useState('')
  const [overrideReason, setOverrideReason] = useState<OverrideReasonCategory | ''>('')
  const [overrideNote, setOverrideNote] = useState('')

  const overrideRequired = useOverrideRequired(aiRecommendation, 'rejected')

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

  const isValid =
    denialCode.length > 0 &&
    clinicalRationale.trim().length >= 10 &&
    (!overrideRequired || overrideReason !== '')

  async function handleConfirm() {
    if (!isValid) return
    await mutateAsync({
      decision: 'rejected',
      ai_assessment_id: aiAssessmentId,
      agreed_with_ai: !overrideRequired,
      override_reason_category: overrideRequired
        ? (overrideReason as OverrideReasonCategory)
        : undefined,
      override_note: overrideRequired && overrideNote ? overrideNote : undefined,
      denial_code: denialCode,
      clinical_rationale: clinicalRationale.trim(),
      time_to_decision_seconds: Math.round((Date.now() - pageOpenedAt) / 1000),
    })
  }

  return (
    <DecisionDrawer
      open
      onClose={onClose}
      title="Deny authorisation"
      subtitle="This decision is final and will be sent back to the provider via Shafafiya."
      aiComparison={{ aiRecommendation, reviewerDecision: 'rejected' }}
      onConfirm={handleConfirm}
      confirmDisabled={!isValid}
      isSubmitting={isPending}
      confirmLabel="Confirm denial"
      confirmTone="red"
      banner={
        <>
          <div className="text-xs text-red-300 bg-red-500/[0.06] border border-red-500/20 rounded-lg px-3 py-2 flex items-start gap-2">
            <AlertTriangle size={12} className="shrink-0 mt-0.5" />
            <span>
              Denials are append-only and are sent back to the requesting provider.
              Make sure your rationale is clinically sound.
            </span>
          </div>
          {error && (
            <div className="text-xs text-red-300 bg-red-500/10 border border-red-500/20 rounded-lg px-3 py-2 mt-2">
              {(error as Error).message}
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
      {/* AI-suggested codes (chips) */}
      {aiSuggested.length > 0 && (
        <div>
          <p className="text-[10px] font-medium text-white/30 uppercase tracking-[0.1em] mb-2">
            AI-suggested denial codes
          </p>
          <div className="flex flex-wrap gap-1.5">
            {aiSuggested.map((code) => (
              <button
                key={code}
                type="button"
                onClick={() => setDenialCode(code)}
                className={cn(
                  'inline-flex items-center px-2.5 py-1 rounded-full text-[11px] font-mono border transition-all',
                  denialCode === code
                    ? 'bg-red-500/15 text-red-300 border-red-500/35'
                    : 'border-white/[0.09] text-white/55 hover:bg-white/[0.04] hover:text-white/85',
                )}
              >
                {code}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Full taxonomy combobox */}
      <div>
        <label className="text-[10px] font-medium text-white/30 uppercase tracking-[0.1em] block mb-2">
          Denial code <span className="text-red-400">*</span>
        </label>
        <DenialCodeCombobox
          value={denialCode}
          onChange={setDenialCode}
          codes={denialCodes ?? []}
        />
        {denialCode && (
          <p className="text-[11px] text-white/55 mt-2 leading-snug">
            {denialCodes?.find((c) => c.code === denialCode)?.description}
          </p>
        )}
      </div>

      {/* Clinical rationale */}
      <div>
        <label className="text-[10px] font-medium text-white/30 uppercase tracking-[0.1em] block mb-2">
          Clinical rationale <span className="text-red-400">*</span>
        </label>
        <textarea
          value={clinicalRationale}
          onChange={(e) => setClinicalRationale(e.target.value)}
          rows={4}
          placeholder="Explain the clinical reasoning for the denial. This is sent to the provider."
          className="w-full bg-white/[0.04] border border-white/[0.07] rounded-lg px-3 py-2 text-sm text-white/75 placeholder:text-white/25 resize-none focus:outline-none focus:border-red-400/40 transition-colors"
        />
        <p className="text-[10px] text-white/30 mt-1">
          Minimum 10 characters. Cite criteria, evidence gaps, or policy clauses where possible.
        </p>
      </div>
    </DecisionDrawer>
  )
}

/* ─── Combobox grouped by category ───────────────────────────────────────── */

interface ComboboxProps {
  value: string
  onChange: (code: string) => void
  codes: DenialCode[]
}

function DenialCodeCombobox({ value, onChange, codes }: ComboboxProps) {
  const grouped = useMemo(() => {
    const map = new Map<string, DenialCode[]>()
    for (const c of codes) {
      if (!map.has(c.category_label)) map.set(c.category_label, [])
      map.get(c.category_label)!.push(c)
    }
    return map
  }, [codes])

  return (
    <div className="relative">
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className={cn(
          'w-full appearance-none rounded-lg pl-3 pr-9 py-2 text-sm font-mono transition-colors focus:outline-none',
          value
            ? 'bg-red-500/[0.06] border border-red-500/30 text-red-200'
            : 'bg-white/[0.04] border border-white/[0.07] text-white/55 focus:border-red-400/40',
        )}
      >
        <option value="" disabled>Select a denial code…</option>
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
      <ChevronDown size={13} className="absolute right-3 top-1/2 -translate-y-1/2 text-white/45 pointer-events-none" />
    </div>
  )
}
