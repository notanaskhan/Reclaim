'use client'

import { useQuery } from '@tanstack/react-query'
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, Legend,
} from 'recharts'
import {
  CheckCircle2, XCircle, Clock, Layers,
  BarChart3, AlertTriangle, TrendingUp, RefreshCw,
  Timer, ShieldCheck, Inbox,
} from 'lucide-react'
import { analyticsApi } from '@/lib/api'
import { Spinner } from '@/components/ui/Spinner'
import { ErrorBoundary } from '@/components/ui/ErrorBoundary'

// ─── Helpers ─────────────────────────────────────────────────────────────────

function pct(v: number): string {
  return `${(v * 100).toFixed(1)}%`
}

function formatTat(minutes: number): string {
  if (minutes < 1) return '<1m'
  if (minutes < 60) return `${Math.round(minutes)}m`
  const h = Math.floor(minutes / 60)
  const m = Math.round(minutes % 60)
  return m > 0 ? `${h}h ${m}m` : `${h}h`
}

// ─── Stat Card ───────────────────────────────────────────────────────────────

function StatCard({
  label, value, sub, icon: Icon, urgent = false, accent = false,
}: {
  label: string; value: string | number; sub?: string
  icon: React.ElementType; urgent?: boolean; accent?: boolean
}) {
  return (
    <div className={`relative rounded-xl border p-5 flex flex-col justify-between bg-white/[0.04] backdrop-blur-sm transition-all duration-200
      ${urgent ? 'border-amber-500/25' : 'border-white/[0.07]'}`}
    >
      <div className="flex items-start justify-between">
        <p className="text-xs text-white/40 font-medium">{label}</p>
        <div className={`w-8 h-8 rounded-lg flex items-center justify-center shrink-0 ${urgent ? 'bg-amber-500/10' : 'bg-white/[0.06]'}`}>
          <Icon size={14} className={urgent ? 'text-amber-400' : 'text-white/30'} />
        </div>
      </div>
      <div className="mt-3">
        <p
          className={`font-display font-extralight text-3xl leading-none ${accent ? 'text-[#7BC4B8]' : 'text-white'}`}
          style={{ letterSpacing: '-0.02em' }}
        >
          {value}
        </p>
        {sub && <p className="text-xs text-white/35 mt-1.5">{sub}</p>}
      </div>
    </div>
  )
}

// ─── Outcome Distribution Bar ────────────────────────────────────────────────

function OutcomeBar({ approved, partial, pending, rejected, total }: {
  approved: number; partial: number; pending: number; rejected: number; total: number
}) {
  if (total === 0) {
    return (
      <div className="rounded-xl border border-white/[0.07] bg-white/[0.04] backdrop-blur-sm p-5">
        <p className="text-sm font-medium text-white/80 mb-3">Outcome Distribution</p>
        <p className="text-sm text-white/30 text-center py-4">No decisions recorded today</p>
      </div>
    )
  }

  const segments = [
    { label: 'Approved', count: approved, color: '#7BC4B8', icon: CheckCircle2 },
    { label: 'Partial', count: partial, color: '#60a5fa', icon: Layers },
    { label: 'Pending Info', count: pending, color: 'rgba(255,255,255,0.35)', icon: Clock },
    { label: 'Rejected', count: rejected, color: '#f87171', icon: XCircle },
  ]

  return (
    <div className="rounded-xl border border-white/[0.07] bg-white/[0.04] backdrop-blur-sm p-5">
      <p className="text-sm font-medium text-white/80 mb-4">Outcome Distribution</p>

      {/* Stacked bar */}
      <div className="flex h-3 rounded-full overflow-hidden bg-white/[0.06] mb-4">
        {segments.map((s) => {
          const w = (s.count / total) * 100
          if (w === 0) return null
          return (
            <div
              key={s.label}
              className="h-full transition-all duration-500"
              style={{ width: `${w}%`, backgroundColor: s.color }}
            />
          )
        })}
      </div>

      {/* Legend */}
      <div className="grid grid-cols-4 gap-3">
        {segments.map((s) => (
          <div key={s.label} className="flex items-center gap-2">
            <div className="w-2 h-2 rounded-full shrink-0" style={{ backgroundColor: s.color }} />
            <div className="min-w-0">
              <p className="text-xs text-white/50 truncate">{s.label}</p>
              <p className="text-sm font-medium text-white/80">
                {s.count}
                <span className="text-white/30 font-normal ml-1 text-xs">
                  {total > 0 ? pct(s.count / total) : '0%'}
                </span>
              </p>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

// ─── Denial Pattern Table ─────────────────────────────────────────────────────

function DenialPatternTable() {
  const { data, isLoading } = useQuery({
    queryKey: ['denial-patterns'],
    queryFn: analyticsApi.denialPatterns,
    refetchInterval: 60_000,
  })

  if (isLoading) {
    return <div className="flex justify-center py-10"><Spinner size="sm" /></div>
  }

  if (!data || data.length === 0) {
    return <p className="text-sm text-white/30 py-6 text-center">No denial patterns in range</p>
  }

  return (
    <div className="overflow-hidden">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-white/[0.06]">
            {['Code', 'Category', 'Count', '%'].map((h, i) => (
              <th key={h} className={`py-2.5 text-[10px] font-medium text-white/25 uppercase tracking-[0.1em] ${i === 0 ? 'text-left' : i === 3 ? 'text-right' : 'text-left'}`}>
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-white/[0.04]">
          {data.map((entry, i) => {
            const displayPct = entry.percentage * 100
            return (
              <tr key={i} className="hover:bg-white/[0.03] transition-colors">
                <td className="py-2.5 font-mono text-xs text-white/70">{entry.denial_code}</td>
                <td className="py-2.5 text-xs text-white/50">{entry.category}</td>
                <td className="py-2.5 text-xs text-white/70 font-medium">{entry.count}</td>
                <td className="py-2.5 text-right">
                  <div className="flex items-center justify-end gap-2">
                    <div className="w-16 h-1 bg-white/[0.08] rounded-full overflow-hidden">
                      <div
                        className="h-full rounded-full bg-[#7BC4B8]"
                        style={{ width: `${Math.min(displayPct, 100)}%` }}
                      />
                    </div>
                    <span className="text-xs text-white/45 w-10 text-right">{displayPct.toFixed(1)}%</span>
                  </div>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

// ─── AI Performance Panel ────────────────────────────────────────────────────

function AIPerformancePanel() {
  const { data, isLoading } = useQuery({
    queryKey: ['ai-accuracy'],
    queryFn: analyticsApi.aiAccuracy,
    refetchInterval: 60_000,
  })

  if (isLoading) return <div className="flex justify-center py-10"><Spinner size="sm" /></div>
  if (!data) return null

  const overrideEntries = Object.entries(data.override_by_category)
  const avgSec = Math.round(data.avg_time_to_decision_seconds)
  const overrideCount = data.total_reviewed - data.agreed_with_ai

  return (
    <div className="space-y-4">
      {/* Key metrics */}
      <div className="grid grid-cols-3 gap-3">
        <div className="bg-white/[0.04] border border-white/[0.06] rounded-lg px-4 py-3 text-center">
          <p className="text-xs text-white/35 mb-1">Agreement</p>
          <p className="font-display font-extralight text-2xl text-[#7BC4B8]" style={{ letterSpacing: '-0.01em' }}>
            {pct(data.agreement_rate)}
          </p>
        </div>
        <div className="bg-white/[0.04] border border-white/[0.06] rounded-lg px-4 py-3 text-center">
          <p className="text-xs text-white/35 mb-1">Reviewed</p>
          <p className="font-display font-extralight text-2xl text-white/80" style={{ letterSpacing: '-0.01em' }}>
            {data.total_reviewed}
          </p>
        </div>
        <div className="bg-white/[0.04] border border-white/[0.06] rounded-lg px-4 py-3 text-center">
          <p className="text-xs text-white/35 mb-1">Avg Decision</p>
          <p className="font-display font-extralight text-2xl text-white/80" style={{ letterSpacing: '-0.01em' }}>
            {avgSec < 60 ? `${avgSec}s` : `${Math.round(avgSec / 60)}m`}
          </p>
        </div>
      </div>

      {/* Override breakdown */}
      {overrideEntries.length > 0 && (
        <div>
          <p className="text-[10px] font-medium text-white/25 uppercase tracking-[0.1em] mb-2">
            Override Reasons ({overrideCount})
          </p>
          <div className="space-y-1.5">
            {overrideEntries.map(([cat, count]) => {
              const catPct = overrideCount > 0 ? (count / overrideCount) * 100 : 0
              return (
                <div key={cat}>
                  <div className="flex justify-between text-xs mb-1">
                    <span className="text-white/50 capitalize">{cat.replace(/_/g, ' ')}</span>
                    <span className="text-white/35">{count}</span>
                  </div>
                  <div className="w-full bg-white/[0.06] rounded-full h-1.5 overflow-hidden">
                    <div className="h-full rounded-full bg-amber-400/70 transition-all" style={{ width: `${catPct}%` }} />
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      )}
    </div>
  )
}

// ─── Trend Chart ──────────────────────────────────────────────────────────────

function TrendChart() {
  const { data, isLoading } = useQuery({
    queryKey: ['trends', 7],
    queryFn: () => analyticsApi.trends(7),
    refetchInterval: 120_000,
  })

  if (isLoading) return <div className="flex justify-center py-10"><Spinner size="sm" /></div>
  if (!data || data.length === 0) {
    return <p className="text-sm text-white/30 py-6 text-center">No trend data available</p>
  }

  const formatted = data.map((d) => ({
    ...d,
    date: new Date(d.date).toLocaleDateString('en-AE', { month: 'short', day: 'numeric' }),
    approval_pct: +(d.approval_rate * 100).toFixed(1),
    denial_pct: +(d.denial_rate * 100).toFixed(1),
    pending_pct: +(d.pending_info_rate * 100).toFixed(1),
  }))

  return (
    <ResponsiveContainer width="100%" height={200}>
      <LineChart data={formatted} margin={{ top: 4, right: 16, left: -8, bottom: 0 }}>
        <CartesianGrid stroke="rgba(255,255,255,0.04)" strokeDasharray="3 3" />
        <XAxis
          dataKey="date"
          tick={{ fontSize: 11, fill: 'rgba(255,255,255,0.3)' }}
          axisLine={false}
          tickLine={false}
        />
        <YAxis
          tickFormatter={(v) => `${v}%`}
          tick={{ fontSize: 11, fill: 'rgba(255,255,255,0.3)' }}
          axisLine={false}
          tickLine={false}
          domain={[0, 100]}
        />
        <Tooltip
          contentStyle={{
            background: '#1A3D37',
            border: '1px solid rgba(255,255,255,0.1)',
            borderRadius: 10,
            fontSize: 12,
            color: 'rgba(255,255,255,0.8)',
          }}
          formatter={(value: number) => [`${value}%`]}
        />
        <Legend
          wrapperStyle={{ fontSize: 11, color: 'rgba(255,255,255,0.4)', paddingTop: 8 }}
        />
        <Line type="monotone" dataKey="approval_pct" name="Approved" stroke="#7BC4B8" strokeWidth={1.5} dot={false} activeDot={{ r: 4 }} />
        <Line type="monotone" dataKey="denial_pct" name="Denied" stroke="#f87171" strokeWidth={1.5} dot={false} activeDot={{ r: 4 }} />
        <Line type="monotone" dataKey="pending_pct" name="Pending Info" stroke="rgba(255,255,255,0.3)" strokeWidth={1.5} dot={false} activeDot={{ r: 4 }} strokeDasharray="4 3" />
      </LineChart>
    </ResponsiveContainer>
  )
}

// ─── Page ─────────────────────────────────────────────────────────────────────

export default function AnalyticsPage() {
  const { data, isLoading, isError, refetch, isFetching } = useQuery({
    queryKey: ['analytics-dashboard'],
    queryFn: analyticsApi.dashboard,
    refetchInterval: 30_000,
  })

  return (
    <div className="px-8 py-8 max-w-6xl mx-auto">
      {/* Header */}
      <div className="flex items-end justify-between mb-8">
        <div>
          <h1
            className="font-display font-extralight text-3xl text-white"
            style={{ letterSpacing: '-0.02em' }}
          >
            Analytics
          </h1>
          <p className="text-white/40 text-sm mt-1">Prior authorisation KPIs and AI performance</p>
        </div>
        <button
          onClick={() => refetch()}
          disabled={isFetching}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-white/[0.1] text-sm text-white/50 hover:bg-white/[0.05] hover:text-white/80 disabled:opacity-40 transition-all"
        >
          <RefreshCw size={13} className={isFetching ? 'animate-spin' : ''} />
          Refresh
        </button>
      </div>

      {isError && (
        <div className="bg-red-500/10 border border-red-500/20 rounded-xl px-5 py-4 mb-6">
          <p className="text-sm font-medium text-red-400">Failed to load analytics data</p>
        </div>
      )}

      {isLoading && (
        <div className="flex justify-center py-16"><Spinner size="lg" /></div>
      )}

      {data && (
        <ErrorBoundary fallbackTitle="Analytics error">
          {/* Row 1: Operational Pulse */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-4">
            <StatCard
              label="Queue Depth"
              value={data.queue_depth}
              sub={data.sla_breached_count > 0
                ? `${data.sla_breached_count} SLA breached`
                : `${data.pending_review} awaiting pickup`}
              icon={Inbox}
              urgent={data.sla_breached_count > 0}
            />
            <StatCard
              label="Avg Turnaround"
              value={formatTat(data.avg_tat_minutes)}
              sub="Received to decision (30d)"
              icon={Timer}
            />
            <StatCard
              label="SLA Compliance"
              value={pct(data.sla_compliance)}
              sub={`${data.sla_breached_count} active breach${data.sla_breached_count !== 1 ? 'es' : ''}`}
              icon={ShieldCheck}
              accent
              urgent={data.sla_compliance < 0.95}
            />
            <StatCard
              label="Requests Today"
              value={data.requests_today}
              sub={`7-day avg: ${data.seven_day_avg}`}
              icon={TrendingUp}
            />
          </div>

          {/* Row 2: Outcome Distribution */}
          <div className="mb-4">
            <OutcomeBar
              approved={data.approved_today}
              partial={data.partial_today}
              pending={data.pending_info_today}
              rejected={data.rejected_today}
              total={data.approved_today + data.partial_today + data.pending_info_today + data.rejected_today}
            />
          </div>

          {/* Row 3: Charts */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-4">
            <div className="rounded-xl border border-white/[0.07] bg-white/[0.04] backdrop-blur-sm p-5">
              <p className="text-sm font-medium text-white/80 mb-0.5">7-Day Trend</p>
              <p className="text-xs text-white/35 mb-4">Approval, denial and pending-info rates</p>
              <TrendChart />
            </div>

            <div className="rounded-xl border border-white/[0.07] bg-white/[0.04] backdrop-blur-sm p-5">
              <p className="text-sm font-medium text-white/80 mb-0.5">AI Performance</p>
              <p className="text-xs text-white/35 mb-4">Reviewer agreement and override breakdown (30d)</p>
              <AIPerformancePanel />
            </div>
          </div>

          {/* Row 4: Denial Patterns */}
          <div className="rounded-xl border border-white/[0.07] bg-white/[0.04] backdrop-blur-sm p-5">
            <p className="text-sm font-medium text-white/80 mb-0.5">Denial Patterns</p>
            <p className="text-xs text-white/35 mb-4">Top denial codes by frequency (30d)</p>
            <DenialPatternTable />
          </div>
        </ErrorBoundary>
      )}
    </div>
  )
}
