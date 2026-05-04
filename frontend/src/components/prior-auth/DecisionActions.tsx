'use client'

import { useState } from 'react'
import { useRouter } from 'next/navigation'
import { CheckCircle2, XCircle, AlertTriangle, Info } from 'lucide-react'
import { cn } from '@/lib/utils'
import { ApprovalForm } from './ApprovalForm'
import { PartialApprovalForm } from './PartialApprovalForm'
import { RequestInfoForm } from './RequestInfoForm'
import { DenialForm } from './DenialForm'
import type { AIAssessment, PriorAuthDetail, ReviewerDecisionType } from '@/lib/types'

interface ButtonDef {
  decision: ReviewerDecisionType
  label: string
  icon: React.ElementType
  className: string
}

const BUTTONS: ButtonDef[] = [
  {
    decision: 'full_auth',
    label: 'Approve',
    icon: CheckCircle2,
    className:
      'border-[#7BC4B8]/25 text-white/55 hover:bg-[#7BC4B8]/10 hover:text-[#7BC4B8] hover:border-[#7BC4B8]/40',
  },
  {
    decision: 'partial_auth',
    label: 'Partial',
    icon: CheckCircle2,
    className:
      'border-white/[0.09] text-white/55 hover:bg-teal-500/10 hover:text-teal-300 hover:border-teal-500/30',
  },
  {
    decision: 'pending_info',
    label: 'Request Info',
    icon: Info,
    className:
      'border-white/[0.09] text-white/55 hover:bg-amber-500/10 hover:text-amber-400 hover:border-amber-500/30',
  },
  {
    decision: 'rejected',
    label: 'Deny',
    icon: XCircle,
    className:
      'border-red-500/20 text-white/55 hover:bg-red-500/10 hover:text-red-400 hover:border-red-500/30',
  },
]

interface DecisionActionsProps {
  detail: PriorAuthDetail
  aiAssessment: AIAssessment
  pageOpenedAt: number
}

export function DecisionActions({ detail, aiAssessment, pageOpenedAt }: DecisionActionsProps) {
  const router = useRouter()
  const [openDecision, setOpenDecision] = useState<ReviewerDecisionType | null>(null)

  const aiRec = aiAssessment.overall_recommendation
  const close = () => setOpenDecision(null)
  const onSuccess = () => {
    setOpenDecision(null)
    router.push('/queue')
  }

  return (
    <>
      <div className="flex items-center gap-2 flex-wrap">
        {BUTTONS.map(({ decision, label, icon: Icon, className }) => (
          <button
            key={decision}
            onClick={() => setOpenDecision(decision)}
            className={cn(
              'inline-flex items-center gap-2 px-4 py-2.5 rounded-lg border text-sm font-medium transition-all duration-200',
              className,
            )}
          >
            <Icon size={14} />
            {label}
          </button>
        ))}
      </div>

      {!aiRec && (
        <div className="mt-3 flex items-center gap-2">
          <AlertTriangle size={12} className="text-amber-400 shrink-0" />
          <p className="text-xs text-amber-400/80">
            AI assessment is still processing — your decision will be recorded as a manual review.
          </p>
        </div>
      )}

      {openDecision === 'full_auth' && (
        <ApprovalForm
          detail={detail}
          aiAssessmentId={aiAssessment.id}
          aiRecommendation={aiRec}
          pageOpenedAt={pageOpenedAt}
          onClose={close}
          onSuccess={onSuccess}
        />
      )}
      {openDecision === 'partial_auth' && (
        <PartialApprovalForm
          detail={detail}
          aiAssessmentId={aiAssessment.id}
          aiRecommendation={aiRec}
          aiAssessment={aiAssessment}
          pageOpenedAt={pageOpenedAt}
          onClose={close}
          onSuccess={onSuccess}
        />
      )}
      {openDecision === 'pending_info' && (
        <RequestInfoForm
          detail={detail}
          aiAssessmentId={aiAssessment.id}
          aiRecommendation={aiRec}
          aiAssessment={aiAssessment}
          onClose={close}
          onSuccess={onSuccess}
        />
      )}
      {openDecision === 'rejected' && (
        <DenialForm
          detail={detail}
          aiAssessmentId={aiAssessment.id}
          aiRecommendation={aiRec}
          aiAssessment={aiAssessment}
          pageOpenedAt={pageOpenedAt}
          onClose={close}
          onSuccess={onSuccess}
        />
      )}
    </>
  )
}
