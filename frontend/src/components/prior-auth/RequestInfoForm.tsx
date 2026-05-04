'use client'

import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Info, Plus, X } from 'lucide-react'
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
  OverrideReasonCategory,
  PriorAuthDetail,
  RequestInfoPayload,
} from '@/lib/types'

/**
 * Standard missing-element categories that reviewers most commonly request.
 * Each chip becomes one entry in the InformationRequest.missing_elements list.
 */
const STANDARD_ELEMENTS: { value: string; label: string }[] = [
  { value: 'chief_complaint',     label: 'Chief complaint' },
  { value: 'history_present',     label: 'History of present illness' },
  { value: 'objective_findings',  label: 'Objective findings / physical exam' },
  { value: 'imaging_report',      label: 'Imaging report' },
  { value: 'lab_values',          label: 'Lab values' },
  { value: 'prior_treatment',     label: 'Prior treatment & response' },
  { value: 'functional_status',   label: 'Functional status' },
  { value: 'dosage_frequency',    label: 'Dosage & frequency' },
  { value: 'surgical_notes',      label: 'Surgical notes' },
  { value: 'pathology_report',    label: 'Pathology report' },
  { value: 'consultation_notes',  label: 'Consultation notes' },
]

interface RequestInfoFormProps {
  detail: PriorAuthDetail
  aiRecommendation: AIRecommendation | null
  aiAssessment: AIAssessment | null
  /**
   * Required for the AI-comparison strip and override gate but not sent on
   * /request-info because that endpoint does not record AI agreement today.
   */
  aiAssessmentId: string
  onClose: () => void
  onSuccess: () => void
}

export function RequestInfoForm({
  detail,
  aiRecommendation,
  aiAssessment,
  onClose,
  onSuccess,
}: RequestInfoFormProps) {
  // mark unused for lint — intentionally kept on the prop list for symmetry
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  const _aiAssessmentId = ''
  const queryClient = useQueryClient()

  // Prefill from AI's documentation gaps when available.
  const aiSuggested =
    aiAssessment?.reviewer_briefing?.documentation_gaps?.map((g) => g.element).filter(Boolean) ?? []
  const initialSelected = new Set(
    STANDARD_ELEMENTS.filter((s) =>
      aiSuggested.some((g) => g.toLowerCase().includes(s.value.split('_')[0])),
    ).map((s) => s.value),
  )

  const [selected, setSelected] = useState<Set<string>>(initialSelected)
  const [customElement, setCustomElement] = useState('')
  const [customElements, setCustomElements] = useState<string[]>([])
  const [note, setNote] = useState('')
  const [overrideReason, setOverrideReason] = useState<OverrideReasonCategory | ''>('')
  const [overrideNote, setOverrideNote] = useState('')

  const overrideRequired = useOverrideRequired(aiRecommendation, 'pending_info')

  const { mutateAsync, isPending, error } = useMutation({
    mutationFn: (payload: RequestInfoPayload) =>
      priorAuthApi.requestInfo(detail.id, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['prior-auth-queue'] })
      queryClient.invalidateQueries({ queryKey: ['prior-auth', detail.id] })
      onSuccess()
    },
  })

  const totalElements = selected.size + customElements.length
  const isValid = totalElements > 0 && (!overrideRequired || overrideReason !== '')

  function toggle(value: string) {
    setSelected((prev) => {
      const next = new Set(prev)
      if (next.has(value)) next.delete(value)
      else next.add(value)
      return next
    })
  }

  function addCustomElement() {
    const trimmed = customElement.trim()
    if (!trimmed) return
    if (customElements.includes(trimmed)) return
    setCustomElements((prev) => [...prev, trimmed])
    setCustomElement('')
  }

  function removeCustomElement(idx: number) {
    setCustomElements((prev) => prev.filter((_, i) => i !== idx))
  }

  async function handleConfirm() {
    if (!isValid) return
    const standardItems = [...selected].map((value) => ({
      element: STANDARD_ELEMENTS.find((s) => s.value === value)?.label ?? value,
      importance: 'required' as const,
      denial_code: 'AUTH-012',
    }))
    const customItems = customElements.map((el) => ({
      element: el,
      importance: 'required' as const,
      denial_code: 'AUTH-012',
    }))
    const finalNote = (overrideRequired && overrideNote ? `[override] ${overrideNote}\n` : '') + note
    await mutateAsync({
      missing_elements: [...standardItems, ...customItems],
      note: finalNote.trim() || undefined,
    })
  }

  return (
    <DecisionDrawer
      open
      onClose={onClose}
      title="Request more information"
      subtitle="Send a structured information request back to the provider."
      aiComparison={{ aiRecommendation, reviewerDecision: 'pending_info' }}
      onConfirm={handleConfirm}
      confirmDisabled={!isValid}
      isSubmitting={isPending}
      confirmLabel={`Send request (${totalElements})`}
      confirmTone="amber"
      banner={
        <>
          {error && (
            <div className="text-xs text-red-300 bg-red-500/10 border border-red-500/20 rounded-lg px-3 py-2">
              {(error as Error).message}
            </div>
          )}
          {totalElements === 0 && (
            <div className="text-xs text-white/45 bg-white/[0.03] border border-white/[0.07] rounded-lg px-3 py-2 flex items-center gap-2">
              <Info size={12} />
              Select at least one missing element to send a request.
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
      {/* Standard elements */}
      <div>
        <p className="text-[10px] font-medium text-white/30 uppercase tracking-[0.1em] mb-3">
          Missing elements requested
        </p>
        <div className="flex flex-wrap gap-2">
          {STANDARD_ELEMENTS.map(({ value, label }) => {
            const active = selected.has(value)
            return (
              <button
                key={value}
                type="button"
                onClick={() => toggle(value)}
                className={cn(
                  'inline-flex items-center px-3 py-1.5 rounded-full text-[11px] font-medium border transition-all',
                  active
                    ? 'bg-amber-500/15 text-amber-200 border-amber-500/35'
                    : 'border-white/[0.09] text-white/55 hover:bg-white/[0.04] hover:text-white/85',
                )}
              >
                {label}
              </button>
            )
          })}
        </div>
        {aiSuggested.length > 0 && initialSelected.size > 0 && (
          <p className="text-[10px] text-white/35 mt-2">
            Pre-selected from the AI's documentation gap analysis. Adjust as needed.
          </p>
        )}
      </div>

      {/* Custom elements */}
      <div>
        <label className="text-[10px] font-medium text-white/30 uppercase tracking-[0.1em] block mb-2">
          Custom request <span className="font-normal text-white/30 normal-case">(optional)</span>
        </label>
        <div className="flex items-center gap-2">
          <input
            type="text"
            value={customElement}
            onChange={(e) => setCustomElement(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') {
                e.preventDefault()
                addCustomElement()
              }
            }}
            placeholder="e.g. Echocardiogram report from June visit"
            className="flex-1 bg-white/[0.04] border border-white/[0.07] rounded-lg px-3 py-2 text-sm text-white/75 placeholder:text-white/25 focus:outline-none focus:border-amber-500/40 transition-colors"
          />
          <button
            type="button"
            onClick={addCustomElement}
            disabled={!customElement.trim()}
            className="px-3 py-2 rounded-lg border border-white/[0.09] text-xs text-white/55 hover:bg-white/[0.05] hover:text-white/85 transition-all disabled:opacity-30"
          >
            <Plus size={12} />
          </button>
        </div>
        {customElements.length > 0 && (
          <div className="flex flex-wrap gap-1.5 mt-2">
            {customElements.map((el, idx) => (
              <span
                key={idx}
                className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] bg-amber-500/10 text-amber-200 border border-amber-500/25"
              >
                {el}
                <button
                  type="button"
                  onClick={() => removeCustomElement(idx)}
                  className="text-amber-400/70 hover:text-amber-200"
                >
                  <X size={10} />
                </button>
              </span>
            ))}
          </div>
        )}
      </div>

      {/* Message to provider */}
      <div>
        <label className="text-[10px] font-medium text-white/30 uppercase tracking-[0.1em] block mb-2">
          Message to provider <span className="font-normal text-white/30 normal-case">(optional)</span>
        </label>
        <textarea
          value={note}
          onChange={(e) => setNote(e.target.value)}
          rows={3}
          placeholder="Add any clinical context or specific clarifications you need…"
          className="w-full bg-white/[0.04] border border-white/[0.07] rounded-lg px-3 py-2 text-sm text-white/75 placeholder:text-white/25 resize-none focus:outline-none focus:border-amber-500/40 transition-colors"
        />
      </div>
    </DecisionDrawer>
  )
}
