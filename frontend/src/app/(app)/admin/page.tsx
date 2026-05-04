'use client'

import { useRef, useState } from 'react'
import { useQuery, useMutation } from '@tanstack/react-query'
import { Wifi, WifiOff, Upload, CheckCircle2, XCircle, AlertTriangle, RefreshCw } from 'lucide-react'
import { adminApi } from '@/lib/api'
import { Spinner } from '@/components/ui/Spinner'
import { ErrorBoundary } from '@/components/ui/ErrorBoundary'
import { cn } from '@/lib/utils'

// ─── Shafafiya Status Card ────────────────────────────────────────────────────

function ShafafiyaStatusCard() {
  const { data, isLoading, refetch, isFetching } = useQuery({
    queryKey: ['shafafiya-status'],
    queryFn: adminApi.shafafiyaStatus,
    refetchInterval: 30_000,
    retry: false,
  })

  const connected = data?.status === 'connected'

  return (
    <div className="rounded-xl border border-white/[0.07] bg-white/[0.04] p-5">
      <div className="flex items-start justify-between mb-4">
        <div>
          <p className="text-xs text-white/40 font-medium mb-0.5">Shafafiya Connector</p>
          <div className="flex items-center gap-2 mt-2">
            {isLoading ? (
              <Spinner size="sm" />
            ) : connected ? (
              <>
                <span className="relative flex h-2 w-2">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-[#7BC4B8] opacity-60" />
                  <span className="relative inline-flex rounded-full h-2 w-2 bg-[#7BC4B8]" />
                </span>
                <span className="text-sm font-medium text-[#7BC4B8]">Connected</span>
              </>
            ) : data?.status === 'error' ? (
              <>
                <XCircle size={14} className="text-red-400" />
                <span className="text-sm font-medium text-red-400">Error</span>
              </>
            ) : (
              <>
                <WifiOff size={14} className="text-white/35" />
                <span className="text-sm font-medium text-white/40">Disconnected</span>
              </>
            )}
          </div>
        </div>
        <button
          onClick={() => refetch()}
          disabled={isFetching}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-white/[0.09] text-xs text-white/40 hover:bg-white/[0.05] hover:text-white/70 disabled:opacity-40 transition-all"
        >
          <RefreshCw size={11} className={isFetching ? 'animate-spin' : ''} />
          Refresh
        </button>
      </div>

      {data && (
        <div className="space-y-1.5">
          <div className="flex justify-between text-xs py-1.5 border-b border-white/[0.05]">
            <span className="text-white/35">Last polled</span>
            <span className="text-white/60">
              {data.last_polled_at
                ? new Date(data.last_polled_at).toLocaleTimeString('en-AE')
                : '—'}
            </span>
          </div>
          <div className="flex justify-between text-xs py-1.5 border-b border-white/[0.05]">
            <span className="text-white/35">Transactions today</span>
            <span className="text-white/60 font-medium">{data.transactions_today}</span>
          </div>
          {data.error_message && (
            <div className="mt-3 px-3 py-2.5 bg-red-500/10 border border-red-500/20 rounded-lg">
              <p className="text-xs text-red-400">{data.error_message}</p>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

// ─── Criteria Upload ──────────────────────────────────────────────────────────

function CriteriaUploadCard() {
  const fileRef = useRef<HTMLInputElement>(null)
  const [fileName, setFileName] = useState<string | null>(null)

  const { mutate, isPending, isSuccess, isError, error, reset } = useMutation({
    mutationFn: (file: File) => {
      const fd = new FormData()
      fd.append('file', file)
      return adminApi.ingestCriteria(fd)
    },
    onSuccess: () => setFileName(null),
  })

  function handleFile(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    if (!file) return
    setFileName(file.name)
    reset()
  }

  function handleUpload() {
    const file = fileRef.current?.files?.[0]
    if (!file) return
    mutate(file)
  }

  return (
    <div className="rounded-xl border border-white/[0.07] bg-white/[0.04] p-5">
      <p className="text-xs text-white/40 font-medium mb-1">Clinical Criteria Library</p>
      <p className="text-xs text-white/25 mb-4">
        Upload a DoH guideline PDF to ingest and vectorise clinical criteria. New criteria supplement existing ones.
      </p>

      {/* Drop zone */}
      <label
        className={cn(
          'block rounded-lg border-2 border-dashed px-5 py-6 text-center cursor-pointer transition-colors',
          fileName
            ? 'border-[#7BC4B8]/40 bg-[#7BC4B8]/[0.04]'
            : 'border-white/[0.12] hover:border-white/20 hover:bg-white/[0.03]',
        )}
      >
        <input
          ref={fileRef}
          type="file"
          accept=".pdf"
          className="hidden"
          onChange={handleFile}
        />
        <Upload size={18} className={cn('mx-auto mb-2', fileName ? 'text-[#7BC4B8]' : 'text-white/25')} />
        <p className={cn('text-sm font-medium', fileName ? 'text-[#7BC4B8]' : 'text-white/40')}>
          {fileName ?? 'Select a PDF guideline'}
        </p>
        {!fileName && <p className="text-xs text-white/20 mt-1">PDF only</p>}
      </label>

      {/* Actions */}
      {fileName && !isSuccess && (
        <button
          onClick={handleUpload}
          disabled={isPending}
          className="mt-3 w-full py-2.5 rounded-lg bg-[#7BC4B8]/15 text-[#7BC4B8] border border-[#7BC4B8]/30 text-sm font-medium hover:bg-[#7BC4B8]/25 disabled:opacity-40 transition-all"
        >
          {isPending ? 'Ingesting…' : 'Ingest Criteria'}
        </button>
      )}

      {isSuccess && (
        <div className="mt-3 flex items-center gap-2 px-4 py-3 bg-[#7BC4B8]/10 border border-[#7BC4B8]/20 rounded-lg">
          <CheckCircle2 size={14} className="text-[#7BC4B8]" />
          <p className="text-sm text-[#7BC4B8]">Criteria ingested successfully</p>
        </div>
      )}

      {isError && (
        <div className="mt-3 flex items-start gap-2 px-4 py-3 bg-red-500/10 border border-red-500/20 rounded-lg">
          <AlertTriangle size={14} className="text-red-400 shrink-0 mt-0.5" />
          <p className="text-sm text-red-400">{(error as Error).message}</p>
        </div>
      )}
    </div>
  )
}

// ─── Benefit Schedule Upload ──────────────────────────────────────────────────

function BenefitScheduleCard() {
  const [json, setJson] = useState('')
  const [parseError, setParseError] = useState<string | null>(null)

  const { mutate, isPending, isSuccess, isError, error, reset } = useMutation({
    mutationFn: (payload: unknown) => adminApi.updateBenefitSchedule(payload),
    onSuccess: () => { setJson(''); setParseError(null) },
  })

  function handleSubmit() {
    setParseError(null)
    reset()
    let parsed: unknown
    try {
      parsed = JSON.parse(json)
    } catch {
      setParseError('Invalid JSON — please check your input')
      return
    }
    mutate(parsed)
  }

  return (
    <div className="rounded-xl border border-white/[0.07] bg-white/[0.04] p-5">
      <p className="text-xs text-white/40 font-medium mb-1">Benefit Schedule</p>
      <p className="text-xs text-white/25 mb-4">
        Paste a JSON benefit schedule object to update payer benefit definitions.
      </p>

      <textarea
        value={json}
        onChange={(e) => { setJson(e.target.value); setParseError(null); reset() }}
        rows={8}
        placeholder={'{\n  "payer_id": "...",\n  "schedules": [...]\n}'}
        className="w-full bg-white/[0.04] border border-white/[0.07] rounded-lg px-4 py-3 text-xs font-mono text-white/65 placeholder:text-white/15 resize-none focus:outline-none focus:border-[#7BC4B8]/40 transition-colors"
      />

      {parseError && (
        <p className="text-xs text-red-400 mt-1.5">{parseError}</p>
      )}

      <button
        onClick={handleSubmit}
        disabled={!json.trim() || isPending}
        className="mt-3 w-full py-2.5 rounded-lg bg-white/[0.06] text-white/60 border border-white/[0.09] text-sm font-medium hover:bg-white/[0.1] hover:text-white/80 disabled:opacity-40 transition-all"
      >
        {isPending ? 'Updating…' : 'Update Benefit Schedule'}
      </button>

      {isSuccess && (
        <div className="mt-3 flex items-center gap-2 px-4 py-3 bg-[#7BC4B8]/10 border border-[#7BC4B8]/20 rounded-lg">
          <CheckCircle2 size={14} className="text-[#7BC4B8]" />
          <p className="text-sm text-[#7BC4B8]">Benefit schedule updated</p>
        </div>
      )}

      {isError && (
        <div className="mt-3 flex items-start gap-2 px-4 py-3 bg-red-500/10 border border-red-500/20 rounded-lg">
          <AlertTriangle size={14} className="text-red-400 shrink-0 mt-0.5" />
          <p className="text-sm text-red-400">{(error as Error).message}</p>
        </div>
      )}
    </div>
  )
}

// ─── Page ─────────────────────────────────────────────────────────────────────

export default function AdminPage() {
  return (
    <div className="px-8 py-8 max-w-4xl mx-auto">
      {/* Header */}
      <div className="mb-8">
        <h1
          className="font-display font-extralight text-3xl text-white"
          style={{ letterSpacing: '-0.02em' }}
        >
          Admin
        </h1>
        <p className="text-white/40 text-sm mt-1">
          Connector health, criteria ingestion, and benefit schedule management
        </p>
      </div>

      <ErrorBoundary fallbackTitle="Admin panel error">
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <ShafafiyaStatusCard />
          <CriteriaUploadCard />
        </div>
        <div className="mt-4">
          <BenefitScheduleCard />
        </div>

        {/* Tenant list placeholder */}
        <div className="mt-4 rounded-xl border border-white/[0.07] bg-white/[0.04] p-5">
          <p className="text-xs text-white/40 font-medium mb-1">Tenants</p>
          <p className="text-xs text-white/25 mb-3">
            Tenant management is read-only in Phase 1. Configuration is handled via environment variables.
          </p>
          <div className="px-4 py-3 bg-white/[0.03] border border-white/[0.05] rounded-lg">
            <p className="text-xs text-white/30 italic">Tenant management UI — Phase 2</p>
          </div>
        </div>
      </ErrorBoundary>
    </div>
  )
}
