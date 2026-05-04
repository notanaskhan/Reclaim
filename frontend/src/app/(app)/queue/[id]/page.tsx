'use client'

import { useParams, useRouter } from 'next/navigation'
import { useQuery } from '@tanstack/react-query'
import { useRef, useState } from 'react'
import { ArrowLeft, Brain, ListTree, RefreshCw, ShieldCheck } from 'lucide-react'
import { priorAuthApi } from '@/lib/api'
import { Spinner } from '@/components/ui/Spinner'
import { ErrorBoundary } from '@/components/ui/ErrorBoundary'
import { CaseDetailPanel } from '@/components/prior-auth/CaseDetailPanel'
import { AIBriefingPanel } from '@/components/prior-auth/AIBriefingPanel'
import { AuditTrailPanel } from '@/components/prior-auth/AuditTrailPanel'
import { DecisionActions } from '@/components/prior-auth/DecisionActions'
import { PriorAuthStatusBadge } from '@/components/prior-auth/StatusBadge'

type RightTab = 'briefing' | 'audit'

export default function QueueDetailPage() {
  const { id } = useParams<{ id: string }>()
  const router = useRouter()
  const [tab, setTab] = useState<RightTab>('briefing')
  const pageOpenedAt = useRef(Date.now())

  // Poll the case while it is in-flight; ease off once a terminal state is reached.
  const { data, isLoading, isError, error, isFetching } = useQuery({
    queryKey: ['prior-auth', id],
    queryFn: () => priorAuthApi.get(id),
    enabled: !!id,
    refetchInterval: (q) => {
      const status = q.state.data?.status
      return status === 'received' || status === 'processing' ? 3000 : false
    },
  })

  const caseStatus = data?.status

  // Audit trail. Refetch aggressively while case is in-flight, slowly otherwise.
  const auditQuery = useQuery({
    queryKey: ['prior-auth', id, 'audit'],
    queryFn: () => priorAuthApi.getAudit(id),
    enabled: !!id,
    refetchInterval: () =>
      caseStatus === 'received' || caseStatus === 'processing' ? 3000 : 30_000,
  })

  if (isLoading) {
    return (
      <div className="flex items-center justify-center min-h-[60vh]">
        <Spinner size="lg" />
      </div>
    )
  }

  if (isError || !data) {
    return (
      <div className="px-8 py-8 max-w-5xl mx-auto">
        <div className="bg-red-500/10 border border-red-500/20 rounded-xl px-6 py-5">
          <p className="text-sm font-medium text-red-400">Failed to load case</p>
          <p className="text-xs text-red-400/70 mt-1">{(error as Error)?.message}</p>
        </div>
      </div>
    )
  }

  const assessment = data.latest_assessment
  const inFlight = caseStatus === 'received' || caseStatus === 'processing'

  return (
    <ErrorBoundary fallbackTitle="Case detail error">
      <div className="px-8 py-8 max-w-7xl mx-auto">
        {/* Back */}
        <button
          onClick={() => router.push('/queue')}
          className="inline-flex items-center gap-1.5 text-sm text-white/40 hover:text-white/70 mb-6 transition-colors"
        >
          <ArrowLeft size={13} />
          Queue
        </button>

        {/* Page header */}
        <div className="flex items-start justify-between gap-4 mb-6 flex-wrap">
          <div>
            <div className="flex items-center gap-3 flex-wrap">
              <h1
                className="font-display font-extralight text-2xl text-white"
                style={{ letterSpacing: '-0.02em' }}
              >
                {data.member ? `${data.member.first_name} ${data.member.last_name}` : 'Unknown member'}
              </h1>
              <PriorAuthStatusBadge status={data.status} />
              {inFlight && isFetching && (
                <span className="inline-flex items-center gap-1.5 text-[11px] text-[#7BC4B8]/80">
                  <RefreshCw size={11} className="animate-spin" />
                  Live
                </span>
              )}
            </div>
            <p className="text-xs font-mono text-white/30 mt-1">
              {data.shafafiya_authorization_id ?? data.id}
            </p>
          </div>

          {/* Pre-auth sidebar pill — shown when an auth number exists */}
          {data.authorisation_number && (
            <div className="rounded-xl border border-[#7BC4B8]/20 bg-[#7BC4B8]/[0.06] px-4 py-3 min-w-[200px]">
              <div className="flex items-center gap-2 mb-1.5">
                <ShieldCheck size={13} className="text-[#7BC4B8]" />
                <span className="text-[10px] font-medium text-[#7BC4B8]/70 uppercase tracking-[0.1em]">
                  Auth Number
                </span>
              </div>
              <p className="font-mono text-sm text-[#7BC4B8] font-medium">
                {data.authorisation_number}
              </p>
            </div>
          )}
        </div>

        {/* Decision bar — only if pending review */}
        {(data.status === 'received' || data.status === 'processing') && assessment && (
          <div className="rounded-xl border border-white/[0.07] bg-white/[0.04] px-5 py-4 mb-6">
            <p className="text-[10px] font-medium text-white/25 uppercase tracking-[0.1em] mb-3">
              Reviewer Decision
            </p>
            <DecisionActions
              detail={data}
              aiAssessment={assessment}
              pageOpenedAt={pageOpenedAt.current}
            />
          </div>
        )}

        {/* Two-column layout */}
        <div className="grid grid-cols-1 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] gap-6">
          {/* Left — Case detail */}
          <div className="min-w-0">
            <p className="text-[10px] font-medium text-white/25 uppercase tracking-[0.1em] mb-3">
              Case Detail
            </p>
            <CaseDetailPanel detail={data} />
          </div>

          {/* Right — Tab switcher: AI Briefing | Audit Trail */}
          <div className="min-w-0">
            <div className="mb-3 flex items-center gap-1 p-1 rounded-lg border border-white/[0.07] bg-white/[0.03] w-fit">
              <button
                onClick={() => setTab('briefing')}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-[12px] font-medium transition-all ${
                  tab === 'briefing'
                    ? 'bg-white/[0.08] text-white/90'
                    : 'text-white/45 hover:text-white/70'
                }`}
              >
                <Brain size={12} />
                AI Briefing
              </button>
              <button
                onClick={() => setTab('audit')}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-[12px] font-medium transition-all ${
                  tab === 'audit'
                    ? 'bg-white/[0.08] text-white/90'
                    : 'text-white/45 hover:text-white/70'
                }`}
              >
                <ListTree size={12} />
                Audit Trail
                {auditQuery.data && (
                  <span className="ml-1 font-mono text-[10px] text-white/30 tabular-nums">
                    {auditQuery.data.total_entries}
                  </span>
                )}
              </button>
            </div>

            {tab === 'briefing' && (
              <>
                {assessment ? (
                  <AIBriefingPanel assessment={assessment} />
                ) : data.status === 'rejected' ? (
                  <div className="rounded-xl border border-red-500/20 bg-red-500/[0.04] p-5">
                    <p className="text-[10px] font-medium text-red-400/70 uppercase tracking-[0.1em] mb-2">
                      No AI Assessment
                    </p>
                    <p className="text-sm text-white/65 leading-relaxed">
                      This case was rejected at the eligibility stage before the AI
                      pipeline ran. Open the <span className="text-[#7BC4B8]">Audit Trail</span> tab
                      to see exactly which check failed and why.
                    </p>
                  </div>
                ) : inFlight ? (
                  <div className="rounded-xl border border-white/[0.07] bg-white/[0.04] px-5 py-8 text-center">
                    <Spinner size="sm" />
                    <p className="text-sm text-white/35 mt-3">AI assessment in progress…</p>
                    <button
                      onClick={() => setTab('audit')}
                      className="text-[11px] text-[#7BC4B8]/80 hover:text-[#7BC4B8] mt-3 transition-colors"
                    >
                      View live pipeline trace →
                    </button>
                  </div>
                ) : (
                  <div className="rounded-xl border border-white/[0.07] bg-white/[0.04] p-5">
                    <p className="text-sm text-white/45 leading-relaxed">
                      No AI briefing available for this case.
                    </p>
                  </div>
                )}
              </>
            )}

            {tab === 'audit' && (
              <AuditTrailPanel
                trail={auditQuery.data}
                caseStatus={data.status}
                isLoading={auditQuery.isLoading}
              />
            )}
          </div>
        </div>
      </div>
    </ErrorBoundary>
  )
}
