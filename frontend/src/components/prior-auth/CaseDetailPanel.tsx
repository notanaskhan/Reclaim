'use client'

import { ENCOUNTER_LABELS } from '@/lib/types'
import type { PriorAuthDetail } from '@/lib/types'
import { PriorAuthStatusBadge } from './StatusBadge'
import { ShieldCheck } from 'lucide-react'

const currencyFmt = new Intl.NumberFormat('en-AE', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const formatAED = (value: number | null | undefined) =>
  value == null ? '—' : `AED ${currencyFmt.format(value)}`

const SOURCE_LABELS: Record<string, string> = {
  shafafiya:  'Shafafiya',
  web_form:   'Web Form',
  tpa_api:    'TPA API',
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-4 py-2 border-b border-white/[0.05] last:border-0">
      <span className="text-xs text-white/35 shrink-0">{label}</span>
      <span className="text-xs font-medium text-white/70 text-right">{value ?? '—'}</span>
    </div>
  )
}

function SectionLabel({ children }: { children: React.ReactNode }) {
  return (
    <p className="text-[10px] font-medium text-white/25 uppercase tracking-[0.1em] mb-2 mt-4 first:mt-0">
      {children}
    </p>
  )
}

export function CaseDetailPanel({ detail }: { detail: PriorAuthDetail }) {
  const { member, policy, provider, diagnoses, activities } = detail

  return (
    <div className="space-y-4">
      {/* Status header */}
      <div className="rounded-xl border border-white/[0.07] bg-white/[0.04] px-5 py-4">
        <div className="flex items-start justify-between gap-4 flex-wrap">
          <div>
            <p className="text-[10px] font-mono text-white/25 mb-1.5">{detail.shafafiya_authorization_id ?? '—'}</p>
            <PriorAuthStatusBadge status={detail.status} />
            {detail.is_complaint && (
              <span className="ml-2 text-[11px] font-medium text-amber-400 inline-flex items-center gap-1">
                ⚠ Complaint
              </span>
            )}
          </div>
          <div className="flex items-center gap-2">
            <span className="text-[11px] px-2 py-0.5 rounded border border-white/[0.08] text-white/35 bg-white/[0.04]">
              {SOURCE_LABELS[detail.source_channel] ?? detail.source_channel}
            </span>
            {detail.encounter_type != null && (
              <span className="text-[11px] px-2 py-0.5 rounded border border-white/[0.08] text-white/35 bg-white/[0.04]">
                {ENCOUNTER_LABELS[detail.encounter_type] ?? detail.encounter_type}
              </span>
            )}
          </div>
        </div>
      </div>

      {/* Member & Policy */}
      {(member || policy) && (
        <div className="rounded-xl border border-white/[0.07] bg-white/[0.04] px-5 py-4">
          {member && (
            <>
              <SectionLabel>Member</SectionLabel>
              <Row label="Name" value={`${member.first_name} ${member.last_name}`} />
              <Row label="Member ID" value={<span className="font-mono">{member.member_id}</span>} />
              <Row label="Emirates ID" value={<span className="font-mono">{member.emirates_id}</span>} />
              <Row label="DOB" value={member.birth_date} />
              <Row label="Gender" value={member.gender} />
            </>
          )}

          {policy && (
            <>
              <SectionLabel>Policy</SectionLabel>
              <Row label="Package" value={policy.package_name} />
              <Row label="Type" value={policy.product_type} />
              <Row
                label="Valid"
                value={
                  policy.start_date && policy.expiry_date
                    ? `${policy.start_date} – ${policy.expiry_date}`
                    : '—'
                }
              />
              <Row label="Status" value={policy.status} />
            </>
          )}
        </div>
      )}

      {/* Provider */}
      {provider && (
        <div className="rounded-xl border border-white/[0.07] bg-white/[0.04] px-5 py-4">
          <SectionLabel>Requesting Facility</SectionLabel>
          <Row label="Name" value={provider.facility_name} />
          <Row label="Type" value={provider.facility_type} />
          <Row label="Emirate" value={provider.emirate} />
          <Row
            label="Network"
            value={
              provider.network_status === 'in_network'
                ? <span className="text-[#7BC4B8]">In-Network</span>
                : <span className="text-amber-400">Out-of-Network</span>
            }
          />
          {provider.jawda_certified && (
            <Row
              label="JAWDA"
              value={
                <span className="inline-flex items-center gap-1 text-[#7BC4B8]">
                  <ShieldCheck size={11} /> Certified
                </span>
              }
            />
          )}
        </div>
      )}

      {/* Diagnoses */}
      {diagnoses.length > 0 && (
        <div className="rounded-xl border border-white/[0.07] bg-white/[0.04] px-5 py-4">
          <SectionLabel>Diagnoses</SectionLabel>
          <div className="space-y-2">
            {diagnoses.map((d) => (
              <div key={d.id} className="flex items-start gap-3 py-1.5 border-b border-white/[0.05] last:border-0">
                <span className="font-mono text-xs text-white/60 shrink-0 w-20">{d.code}</span>
                <div className="flex-1">
                  <p className="text-xs text-white/65">{d.code_description}</p>
                  <span className="text-[10px] text-white/25 capitalize">{d.type}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Activities */}
      {activities.length > 0 && (
        <div className="rounded-xl border border-white/[0.07] bg-white/[0.04] px-5 py-4">
          <SectionLabel>Activities Requested</SectionLabel>
          <div className="space-y-2">
            {activities.map((a) => (
              <div key={a.id} className="flex items-start justify-between gap-3 py-1.5 border-b border-white/[0.05] last:border-0">
                <div className="flex-1">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs text-white/70">{a.code}</span>
                    {a.quantity != null && (
                      <span className="text-[10px] text-white/25">× {a.quantity}</span>
                    )}
                  </div>
                  <p className="text-[11px] text-white/40 mt-0.5">{a.code_description}</p>
                </div>
                <p className="text-xs text-white/60 shrink-0">{formatAED(a.net_amount_aed)}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
