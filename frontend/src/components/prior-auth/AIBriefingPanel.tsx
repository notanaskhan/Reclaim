'use client'

import { useState } from 'react'
import { ChevronDown, ChevronUp, CheckCircle2, MinusCircle, XCircle, AlertTriangle } from 'lucide-react'
import { cn } from '@/lib/utils'
import { AIRecommendationBadge } from './StatusBadge'
import type { AIAssessment, CriterionAssessment, ActivityCoverageResult, CodeFinding } from '@/lib/types'

function EvidenceIcon({ strength }: { strength: CriterionAssessment['evidence_strength'] }) {
  if (strength === 'explicit') return <CheckCircle2 size={13} className="text-[#7BC4B8] shrink-0" />
  if (strength === 'inferred') return <MinusCircle size={13} className="text-amber-400 shrink-0" />
  return <XCircle size={13} className="text-red-400 shrink-0" />
}

function CriterionRow({ item }: { item: CriterionAssessment }) {
  const [expanded, setExpanded] = useState(false)
  return (
    <div className="border border-white/[0.06] rounded-lg overflow-hidden">
      <button
        onClick={() => setExpanded((v) => !v)}
        className="w-full flex items-start gap-3 px-4 py-3 text-left hover:bg-white/[0.04] transition-colors"
      >
        <EvidenceIcon strength={item.evidence_strength} />
        <p className="text-sm text-white/65 flex-1 leading-snug">{item.criterion_text}</p>
        {expanded
          ? <ChevronUp size={13} className="text-white/25 shrink-0 mt-0.5" />
          : <ChevronDown size={13} className="text-white/25 shrink-0 mt-0.5" />}
      </button>
      {expanded && item.evidence_description && (
        <div className="px-4 pb-3 border-t border-white/[0.05]">
          <p className="text-xs text-white/45 mt-2 leading-relaxed">{item.evidence_description}</p>
          {item.applicable_denial_code && (
            <span className="inline-block mt-2 text-[11px] font-mono bg-red-500/10 text-red-400 border border-red-500/20 px-2 py-0.5 rounded">
              {item.applicable_denial_code}
            </span>
          )}
        </div>
      )}
    </div>
  )
}

function CoverageRow({ item }: { item: ActivityCoverageResult }) {
  return (
    <div className="flex items-start justify-between gap-4 py-2 border-b border-white/[0.05] last:border-0 text-sm">
      <div className="flex items-center gap-2">
        {item.covered
          ? <CheckCircle2 size={12} className="text-[#7BC4B8] shrink-0" />
          : <XCircle size={12} className="text-red-400 shrink-0" />}
        <span className="font-mono text-white/65">{item.code}</span>
      </div>
      <div className="text-right">
        {item.covered && item.approved_amount_aed && (
          <p className="text-white/75 font-medium">AED {item.approved_amount_aed}</p>
        )}
        {item.denial_codes.length > 0 && (
          <div className="flex flex-wrap gap-1 justify-end mt-1">
            {item.denial_codes.map((c) => (
              <span key={c} className="text-[10px] font-mono bg-red-500/10 text-red-400 border border-red-500/20 px-1.5 py-0.5 rounded">
                {c}
              </span>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

function CodeFlagRow({ item }: { item: CodeFinding }) {
  return (
    <div className="flex items-start gap-3 py-2 border-b border-white/[0.05] last:border-0">
      <AlertTriangle size={12} className="text-amber-400 shrink-0 mt-0.5" />
      <div className="flex-1">
        <span className="font-mono text-xs text-white/65 mr-2">{item.code}</span>
        <span className="text-xs text-white/45">{item.issue}</span>
      </div>
      {item.denial_code && (
        <span className="text-[10px] font-mono bg-amber-500/10 text-amber-400 border border-amber-500/20 px-1.5 py-0.5 rounded shrink-0">
          {item.denial_code}
        </span>
      )}
    </div>
  )
}

interface AIBriefingPanelProps {
  assessment: AIAssessment
}

export function AIBriefingPanel({ assessment }: AIBriefingPanelProps) {
  const b = assessment.reviewer_briefing

  if (!b) {
    return (
      <div className="rounded-xl border border-white/[0.07] bg-white/[0.04] p-5">
        <p className="text-[10px] font-medium text-white/25 uppercase tracking-[0.1em] mb-2">AI Briefing</p>
        <p className="text-sm text-white/45 leading-relaxed">
          No AI briefing has been generated for this case yet. The pipeline either
          hasn't run or returned a deterministic fallback without a reviewer briefing.
        </p>
      </div>
    )
  }

  const criteria       = b.criteria_assessment   ?? []
  const docGaps        = b.documentation_gaps    ?? []
  const coverage       = b.coverage_findings     ?? []
  const codeFlags      = b.code_flags            ?? []
  const denialCodes    = b.primary_denial_codes  ?? []

  return (
    <div className="space-y-4">
      {/* Recommendation */}
      <div className="rounded-xl border border-white/[0.07] bg-white/[0.04] p-5">
        <div className="flex items-center justify-between mb-3">
          <p className="text-[10px] font-medium text-white/25 uppercase tracking-[0.1em]">AI Recommendation</p>
          {b.recommendation && <AIRecommendationBadge recommendation={b.recommendation} />}
        </div>
        {b.primary_rationale && (
          <p className="text-sm text-white/65 leading-relaxed">{b.primary_rationale}</p>
        )}
        {denialCodes.length > 0 && (
          <div className="flex flex-wrap gap-1.5 mt-3">
            {denialCodes.map((c) => (
              <span key={c} className="text-[11px] font-mono bg-red-500/10 text-red-400 border border-red-500/20 px-2 py-0.5 rounded">
                {c}
              </span>
            ))}
          </div>
        )}
      </div>

      {/* Criteria Assessment */}
      {criteria.length > 0 && (
        <div className="rounded-xl border border-white/[0.07] bg-white/[0.04] p-5">
          <p className="text-[10px] font-medium text-white/25 uppercase tracking-[0.1em] mb-3">Clinical Criteria</p>
          <div className="space-y-2">
            {criteria.map((c) => (
              <CriterionRow key={c.criterion_id} item={c} />
            ))}
          </div>
        </div>
      )}

      {/* Documentation Gaps */}
      {docGaps.length > 0 && (
        <div className="rounded-xl border border-amber-500/20 bg-amber-500/[0.04] p-5">
          <p className="text-[10px] font-medium text-amber-400/70 uppercase tracking-[0.1em] mb-3">Documentation Gaps</p>
          <div className="space-y-2">
            {docGaps.map((g, i) => (
              <div key={i} className="flex items-start gap-3 py-1.5 border-b border-white/[0.05] last:border-0">
                <MinusCircle size={12} className="text-amber-400 shrink-0 mt-0.5" />
                <span className="text-sm text-white/60 flex-1">{g.element}</span>
                {g.denial_code && (
                  <span className="text-[10px] font-mono bg-amber-500/10 text-amber-400 border border-amber-500/20 px-1.5 py-0.5 rounded shrink-0">
                    {g.denial_code}
                  </span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Coverage Findings */}
      {coverage.length > 0 && (
        <div className="rounded-xl border border-white/[0.07] bg-white/[0.04] p-5">
          <p className="text-[10px] font-medium text-white/25 uppercase tracking-[0.1em] mb-3">Coverage Findings</p>
          <div>
            {coverage.map((f) => (
              <CoverageRow key={f.activity_id} item={f} />
            ))}
          </div>
        </div>
      )}

      {/* Code Flags */}
      {codeFlags.length > 0 && (
        <div className="rounded-xl border border-white/[0.07] bg-white/[0.04] p-5">
          <p className="text-[10px] font-medium text-white/25 uppercase tracking-[0.1em] mb-3">Code Flags</p>
          <div>
            {codeFlags.map((f, i) => (
              <CodeFlagRow key={i} item={f} />
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
