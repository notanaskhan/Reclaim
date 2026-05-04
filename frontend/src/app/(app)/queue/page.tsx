'use client'

import { useState } from 'react'
import Link from 'next/link'
import { useQuery } from '@tanstack/react-query'
import { RefreshCw, AlertTriangle, Plus } from 'lucide-react'
import { priorAuthApi } from '@/lib/api'
import { QueueTable } from '@/components/prior-auth/QueueTable'
import { ErrorBoundary } from '@/components/ui/ErrorBoundary'
import { cn } from '@/lib/utils'
import type { PriorAuthStatus } from '@/lib/types'

const TABS: { value: PriorAuthStatus | undefined; label: string }[] = [
  { value: undefined,        label: 'All'            },
  { value: 'received',       label: 'Received'       },
  { value: 'processing',     label: 'Processing'     },
  { value: 'pending_info',   label: 'Pending Info'   },
  { value: 'approved',       label: 'Approved'       },
  { value: 'rejected',       label: 'Rejected'       },
]

export default function QueuePage() {
  const [statusFilter, setStatusFilter] = useState<PriorAuthStatus | undefined>(undefined)

  const { data, isLoading, isError, error, refetch, isFetching } = useQuery({
    queryKey: ['prior-auth-queue', statusFilter],
    queryFn: () => priorAuthApi.list({ status: statusFilter, sort_by: 'sla_deadline' }),
    refetchInterval: 30_000,
  })

  const complaintCount = data?.filter((r) => r.is_complaint).length ?? 0

  return (
    <div className="px-8 py-8 max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex items-end justify-between mb-8">
        <div>
          <h1
            className="font-display font-extralight text-3xl text-white"
            style={{ letterSpacing: '-0.02em' }}
          >
            Prior Auth Queue
          </h1>
          <p className="text-white/40 text-sm mt-1">
            Incoming authorisation requests, sorted by SLA deadline
          </p>
        </div>
        <div className="flex items-center gap-3">
          {complaintCount > 0 && (
            <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-amber-500/10 border border-amber-500/20">
              <AlertTriangle size={12} className="text-amber-400" />
              <span className="text-xs font-medium text-amber-400">
                {complaintCount} complaint{complaintCount > 1 ? 's' : ''}
              </span>
            </div>
          )}
          <Link
            href="/submit"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#7BC4B8]/15 text-[#7BC4B8] border border-[#7BC4B8]/30 text-sm font-medium hover:bg-[#7BC4B8]/25 transition-all"
          >
            <Plus size={13} />
            New submission
          </Link>
          <button
            onClick={() => refetch()}
            disabled={isFetching}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-white/[0.1] text-sm text-white/50 hover:bg-white/[0.05] hover:text-white/80 disabled:opacity-40 transition-all"
          >
            <RefreshCw size={13} className={isFetching ? 'animate-spin' : ''} />
            Refresh
          </button>
        </div>
      </div>

      {/* Status tabs */}
      <div className="flex items-center gap-2 flex-wrap mb-6">
        {TABS.map(({ value, label }) => (
          <button
            key={label}
            onClick={() => setStatusFilter(value)}
            className={cn(
              'px-3.5 py-1.5 rounded-full text-sm border transition-all duration-200',
              statusFilter === value
                ? 'bg-[#7BC4B8]/20 text-[#7BC4B8] border-[#7BC4B8]/40'
                : 'border-white/[0.09] text-white/45 hover:bg-white/[0.05] hover:text-white/70',
            )}
          >
            {label}
            {value === undefined && data && (
              <span className="ml-1.5 text-[11px] text-white/30">{data.length}</span>
            )}
          </button>
        ))}
      </div>

      {/* Error */}
      {isError && (
        <div className="bg-red-500/10 border border-red-500/20 rounded-xl px-5 py-4 mb-6">
          <p className="text-sm font-medium text-red-400">Failed to load queue</p>
          <p className="text-xs text-red-400/70 mt-0.5">{(error as Error).message}</p>
        </div>
      )}

      {/* Table */}
      <ErrorBoundary fallbackTitle="Queue table error">
        <QueueTable items={data ?? []} loading={isLoading} />
      </ErrorBoundary>
    </div>
  )
}
