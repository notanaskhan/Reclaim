'use client'

/**
 * DecisionDrawer — right-side sliding panel shell shared by the four
 * decision-specific reviewer forms (Approve / Partial / Request Info / Deny).
 *
 * Presentational only. The form components compose this shell with their
 * own body, override-reason block, and confirm handler.
 */

import { useEffect, type ReactNode } from 'react'
import { X } from 'lucide-react'
import { cn } from '@/lib/utils'
import type { AIRecommendation, OverrideReasonCategory, ReviewerDecisionType } from '@/lib/types'

export const OVERRIDE_REASONS: { value: OverrideReasonCategory; label: string }[] = [
  { value: 'insufficient_documentation', label: 'Insufficient clinical documentation' },
  { value: 'policy_interpretation',      label: 'Policy interpretation differs' },
  { value: 'clinical_judgment',          label: 'Clinical judgement differs from criteria' },
  { value: 'other',                      label: 'Other' },
]

const DECISION_LABELS: Record<ReviewerDecisionType, string> = {
  full_auth:    'Full authorisation',
  partial_auth: 'Partial authorisation',
  pending_info: 'Request more information',
  rejected:     'Deny',
}

const AI_REC_LABELS: Record<AIRecommendation, string> = {
  full_auth:    'Approve',
  partial_auth: 'Partial approval',
  pending_info: 'Request information',
  rejected:     'Deny',
}

const TONE_CLASSES = {
  mint: 'bg-[#7BC4B8]/20 text-[#7BC4B8] border-[#7BC4B8]/30 hover:bg-[#7BC4B8]/30 disabled:opacity-40',
  amber: 'bg-amber-500/15 text-amber-300 border-amber-500/30 hover:bg-amber-500/25 disabled:opacity-40',
  red: 'bg-red-500/15 text-red-300 border-red-500/30 hover:bg-red-500/25 disabled:opacity-40',
} as const

type Tone = keyof typeof TONE_CLASSES

interface AIComparison {
  aiRecommendation: AIRecommendation | null
  reviewerDecision: ReviewerDecisionType
}

interface DecisionDrawerProps {
  /** Visible state of the drawer. */
  open: boolean
  /** Called when the user dismisses the drawer (Cancel, X, backdrop). */
  onClose: () => void
  /** Title shown in the header. */
  title: string
  /** Optional sub-text under the title. */
  subtitle?: string
  /** When provided AND the AI rec differs from reviewer's pick, show comparison strip. */
  aiComparison?: AIComparison
  /** Called when reviewer confirms the action. Drawer waits on the returned promise. */
  onConfirm: () => Promise<void> | void
  /** Disable the confirm CTA (form invalid). */
  confirmDisabled?: boolean
  /** Mutation in flight. */
  isSubmitting?: boolean
  /** Confirm CTA copy. */
  confirmLabel?: string
  /** Visual tone for the confirm CTA. */
  confirmTone?: Tone
  /** Form body. */
  children: ReactNode
  /** Optional override-reason block; render only when reviewer disagrees with AI. */
  overrideBlock?: ReactNode
  /** Top-of-form context message (e.g. error/warning callouts). */
  banner?: ReactNode
}

export function DecisionDrawer({
  open,
  onClose,
  title,
  subtitle,
  aiComparison,
  onConfirm,
  confirmDisabled,
  isSubmitting,
  confirmLabel = 'Confirm decision',
  confirmTone = 'mint',
  children,
  overrideBlock,
  banner,
}: DecisionDrawerProps) {
  // Esc closes
  useEffect(() => {
    if (!open) return
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape' && !isSubmitting) onClose()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, isSubmitting, onClose])

  if (!open) return null

  const showAi = !!aiComparison && aiComparison.aiRecommendation !== null &&
    AI_TO_DECISION[aiComparison.aiRecommendation] !== aiComparison.reviewerDecision

  return (
    <div className="fixed inset-0 z-50 flex">
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-black/55 backdrop-blur-sm transition-opacity"
        onClick={() => !isSubmitting && onClose()}
      />

      {/* Sliding panel — anchored right */}
      <div className="ml-auto h-full w-full sm:w-[520px] md:w-[560px] lg:w-[600px] relative flex flex-col bg-[#0F2320] border-l border-white/[0.07] shadow-2xl drawer-slide-in">
        {/* Header */}
        <div className="flex items-start justify-between gap-4 px-6 py-5 border-b border-white/[0.07] shrink-0">
          <div>
            <p className="text-[10px] font-medium text-white/30 uppercase tracking-[0.16em]">Reviewer decision</p>
            <h2 className="font-display font-light text-xl text-white/95 mt-1" style={{ letterSpacing: '-0.01em' }}>
              {title}
            </h2>
            {subtitle && <p className="text-xs text-white/45 mt-1">{subtitle}</p>}
          </div>
          <button
            onClick={onClose}
            disabled={isSubmitting}
            className="text-white/30 hover:text-white/70 transition-colors disabled:opacity-30 -mt-0.5"
            aria-label="Close"
          >
            <X size={18} />
          </button>
        </div>

        {/* AI comparison strip */}
        {showAi && aiComparison && aiComparison.aiRecommendation && (
          <div className="px-6 py-3 border-b border-white/[0.06] bg-amber-500/[0.03]">
            <div className="flex items-center justify-between gap-4 text-xs">
              <div className="flex items-center gap-2">
                <span className="text-white/35">AI recommended</span>
                <span className="font-medium text-white/75">
                  {AI_REC_LABELS[aiComparison.aiRecommendation]}
                </span>
              </div>
              <span className="text-white/25">→</span>
              <div className="flex items-center gap-2">
                <span className="text-white/35">Your decision</span>
                <span className="font-medium text-amber-300">
                  {DECISION_LABELS[aiComparison.reviewerDecision]}
                </span>
              </div>
            </div>
          </div>
        )}

        {/* Banner */}
        {banner && (
          <div className="px-6 py-3 border-b border-white/[0.06]">{banner}</div>
        )}

        {/* Body — scrollable */}
        <div className="flex-1 overflow-y-auto px-6 py-5 space-y-5">
          {children}

          {showAi && overrideBlock && (
            <div className="rounded-xl border border-amber-500/20 bg-amber-500/[0.04] p-4 space-y-3">
              <div>
                <p className="text-[10px] font-medium text-amber-400/80 uppercase tracking-[0.1em]">
                  Override reasoning
                </p>
                <p className="text-[11px] text-white/45 mt-1">
                  Required because your decision differs from the AI's recommendation.
                </p>
              </div>
              {overrideBlock}
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex items-center justify-end gap-3 px-6 py-4 border-t border-white/[0.07] shrink-0">
          <button
            onClick={onClose}
            disabled={isSubmitting}
            className="px-4 py-2 rounded-lg border border-white/[0.09] text-sm text-white/55 hover:bg-white/[0.05] hover:text-white/80 transition-all disabled:opacity-40"
          >
            Cancel
          </button>
          <button
            onClick={() => !confirmDisabled && !isSubmitting && void onConfirm()}
            disabled={confirmDisabled || isSubmitting}
            className={cn(
              'px-5 py-2 rounded-lg border text-sm font-medium transition-all',
              TONE_CLASSES[confirmTone],
            )}
          >
            {isSubmitting ? 'Submitting…' : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  )
}

const AI_TO_DECISION: Record<AIRecommendation, ReviewerDecisionType> = {
  full_auth: 'full_auth',
  partial_auth: 'partial_auth',
  pending_info: 'pending_info',
  rejected: 'rejected',
}

/* ─── Override block (used by all four forms) ────────────────────────────── */

interface OverrideBlockProps {
  reason: OverrideReasonCategory | ''
  note: string
  onReasonChange: (r: OverrideReasonCategory) => void
  onNoteChange: (n: string) => void
}

export function OverrideBlock({ reason, note, onReasonChange, onNoteChange }: OverrideBlockProps) {
  return (
    <div className="space-y-3">
      <div className="space-y-2">
        {OVERRIDE_REASONS.map(({ value, label }) => (
          <button
            key={value}
            type="button"
            onClick={() => onReasonChange(value)}
            className={cn(
              'w-full text-left px-3 py-2 rounded-lg border text-xs transition-all',
              reason === value
                ? 'bg-amber-500/12 border-amber-500/35 text-amber-200'
                : 'border-white/[0.07] text-white/55 hover:bg-white/[0.04] hover:text-white/80',
            )}
          >
            {label}
          </button>
        ))}
      </div>
      <textarea
        value={note}
        onChange={(e) => onNoteChange(e.target.value)}
        rows={2}
        placeholder="Additional context (optional)"
        className="w-full bg-white/[0.04] border border-white/[0.07] rounded-lg px-3 py-2 text-xs text-white/75 placeholder:text-white/25 resize-none focus:outline-none focus:border-amber-500/40 transition-colors"
      />
    </div>
  )
}

/* ─── Helper hook for the four forms ─────────────────────────────────────── */

export function useOverrideRequired(
  aiRec: AIRecommendation | null,
  reviewerDecision: ReviewerDecisionType,
): boolean {
  if (!aiRec) return false
  return AI_TO_DECISION[aiRec] !== reviewerDecision
}
