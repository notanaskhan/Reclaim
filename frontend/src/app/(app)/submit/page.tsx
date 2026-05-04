'use client'

import { useState } from 'react'
import { useRouter } from 'next/navigation'
import { useMutation } from '@tanstack/react-query'
import {
  AlertTriangle,
  CheckCircle2,
  FileCode,
  FileText,
  Pencil,
  Plus,
  Sparkles,
  Trash2,
  Upload,
  ArrowRight,
} from 'lucide-react'
import { priorAuthApi } from '@/lib/api'
import { cn } from '@/lib/utils'
import type {
  AuthorizationType,
  EncounterType,
  SubmitActivity,
  SubmitAttachment,
  SubmitDiagnosis,
  SubmitPriorAuthPayload,
} from '@/lib/types'
import { ENCOUNTER_LABELS } from '@/lib/types'

// ─── Form state ───────────────────────────────────────────────────────────────

interface FormState {
  authorization_type: AuthorizationType
  encounter_type: EncounterType
  encounter_facility_id: string
  is_complaint: boolean
  member: {
    member_id: string
    emirates_id: string
    first_name: string
    last_name: string
    birth_date: string
    gender: 'male' | 'female' | ''
    nationality: string
  }
  policy: {
    payer_id: string
    package_name: string
    product_type: 'basic' | 'enhanced' | 'vip'
  }
  provider: {
    sender_id: string
    facility_name: string
    facility_type: string
    emirate: 'dubai' | 'abu_dhabi'
  }
  diagnoses: SubmitDiagnosis[]
  activities: SubmitActivity[]
  clinical_narrative: string
  chief_complaint: string
  symptom_duration_days: string
  attachments: SubmitAttachment[]
}

const INITIAL: FormState = {
  authorization_type: 'authorization',
  encounter_type: 1,
  encounter_facility_id: '',
  is_complaint: false,
  member: {
    member_id: '',
    emirates_id: '',
    first_name: '',
    last_name: '',
    birth_date: '',
    gender: '',
    nationality: '',
  },
  policy: {
    payer_id: '',
    package_name: '',
    product_type: 'enhanced',
  },
  provider: {
    sender_id: '',
    facility_name: '',
    facility_type: 'clinic',
    emirate: 'dubai',
  },
  diagnoses: [{ type: 'principal', code: '', description: '' }],
  activities: [{ code: '', type: 3, description: '', quantity: 1, net: 0, ordering_clinician_id: '' }],
  clinical_narrative: '',
  chief_complaint: '',
  symptom_duration_days: '',
  attachments: [],
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

const ACTIVITY_TYPE_LABELS: Record<number, string> = {
  1: 'Drug (generic)',
  3: 'CPT procedure',
  4: 'HCPCS',
  5: 'Dental',
  8: 'Service',
}

function readFileAsBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => {
      const result = reader.result as string
      const base64 = result.includes(',') ? result.split(',')[1] : result
      resolve(base64)
    }
    reader.onerror = () => reject(new Error(`Failed to read ${file.name}`))
    reader.readAsDataURL(file)
  })
}

function buildPayload(form: FormState): SubmitPriorAuthPayload {
  return {
    authorization_type: form.authorization_type,
    encounter_type: form.encounter_type,
    encounter_facility_id: form.encounter_facility_id || undefined,
    is_complaint: form.is_complaint,
    member: {
      member_id: form.member.member_id.trim(),
      emirates_id: form.member.emirates_id.trim(),
      first_name: form.member.first_name.trim(),
      last_name: form.member.last_name.trim(),
      birth_date: form.member.birth_date || undefined,
      gender: form.member.gender || undefined,
      nationality: form.member.nationality.trim() || undefined,
    },
    policy: {
      payer_id: form.policy.payer_id.trim(),
      package_name: form.policy.package_name.trim() || undefined,
      product_type: form.policy.product_type,
    },
    provider: {
      sender_id: form.provider.sender_id.trim(),
      facility_name: form.provider.facility_name.trim(),
      facility_type: form.provider.facility_type || undefined,
      emirate: form.provider.emirate,
    },
    diagnoses: form.diagnoses
      .filter((d) => d.code.trim())
      .map((d) => ({ type: d.type, code: d.code.trim(), description: d.description?.trim() || undefined })),
    activities: form.activities
      .filter((a) => a.code.trim())
      .map((a) => ({
        code: a.code.trim(),
        type: a.type,
        description: a.description?.trim() || undefined,
        quantity: a.quantity || 1,
        net: a.net || 0,
        ordering_clinician_id: a.ordering_clinician_id?.trim() || undefined,
      })),
    clinical_narrative: form.clinical_narrative.trim() || undefined,
    chief_complaint: form.chief_complaint.trim() || undefined,
    symptom_duration_days: form.symptom_duration_days
      ? parseInt(form.symptom_duration_days, 10)
      : undefined,
    attachments: form.attachments,
  }
}

function validate(form: FormState): string | null {
  if (!form.member.member_id.trim()) return 'Member ID is required'
  if (!form.member.emirates_id.trim()) return 'Emirates ID is required'
  if (!form.member.first_name.trim()) return 'Member first name is required'
  if (!form.member.last_name.trim()) return 'Member last name is required'
  if (!form.policy.payer_id.trim()) return 'Payer ID is required'
  if (!form.provider.sender_id.trim()) return 'Provider facility/sender ID is required'
  if (!form.provider.facility_name.trim()) return 'Provider facility name is required'
  if (!form.diagnoses.some((d) => d.code.trim())) return 'At least one diagnosis is required'
  if (!form.activities.some((a) => a.code.trim())) return 'At least one activity is required'
  return null
}

// ─── Reusable primitives ──────────────────────────────────────────────────────

function FormCard({ title, hint, children }: { title: string; hint?: string; children: React.ReactNode }) {
  return (
    <div className="rounded-xl border border-white/[0.07] bg-white/[0.04] p-5">
      <div className="mb-4">
        <p className="text-xs uppercase tracking-wider text-[#7BC4B8]/80 font-medium">{title}</p>
        {hint && <p className="text-xs text-white/30 mt-1">{hint}</p>}
      </div>
      {children}
    </div>
  )
}

function Field({
  label,
  required,
  hint,
  children,
}: {
  label: string
  required?: boolean
  hint?: string
  children: React.ReactNode
}) {
  return (
    <label className="block">
      <span className="block text-xs text-white/45 mb-1.5">
        {label}
        {required && <span className="text-[#7BC4B8] ml-0.5">*</span>}
      </span>
      {children}
      {hint && <span className="block text-[11px] text-white/25 mt-1">{hint}</span>}
    </label>
  )
}

const inputCls =
  'w-full bg-white/[0.04] border border-white/[0.07] rounded-lg px-3 py-2 text-sm text-white/85 placeholder:text-white/20 focus:outline-none focus:border-[#7BC4B8]/40 focus:bg-white/[0.06] transition-colors'

// ─── Page ─────────────────────────────────────────────────────────────────────

type SubmitMode = 'manual' | 'xml'

export default function SubmitPage() {
  const router = useRouter()
  const [mode, setMode] = useState<SubmitMode>('manual')
  const [form, setForm] = useState<FormState>(INITIAL)
  const [validationError, setValidationError] = useState<string | null>(null)
  const [xmlText, setXmlText] = useState('')
  const [xmlWarnings, setXmlWarnings] = useState<string[]>([])
  const [xmlNotice, setXmlNotice] = useState<string | null>(null)

  const mutation = useMutation({
    mutationFn: (payload: SubmitPriorAuthPayload) => priorAuthApi.submit(payload),
  })

  const parseMutation = useMutation({
    mutationFn: (xml: string) => priorAuthApi.parseXml(xml),
    onSuccess: (data) => {
      // Map parsed payload onto the form state (with safe defaults)
      const p = data.payload
      setForm({
        authorization_type: p.authorization_type,
        encounter_type: p.encounter_type,
        encounter_facility_id: p.encounter_facility_id ?? '',
        is_complaint: p.is_complaint,
        member: {
          member_id: p.member.member_id,
          emirates_id: p.member.emirates_id,
          first_name: p.member.first_name,
          last_name: p.member.last_name,
          birth_date: p.member.birth_date ?? '',
          gender: (p.member.gender as 'male' | 'female' | undefined) ?? '',
          nationality: p.member.nationality ?? '',
        },
        policy: {
          payer_id: p.policy.payer_id,
          package_name: p.policy.package_name ?? '',
          product_type: p.policy.product_type ?? 'enhanced',
        },
        provider: {
          sender_id: p.provider.sender_id,
          facility_name: p.provider.facility_name,
          facility_type: p.provider.facility_type ?? 'clinic',
          emirate: p.provider.emirate ?? 'dubai',
        },
        diagnoses: p.diagnoses.length
          ? p.diagnoses
          : [{ type: 'principal', code: '', description: '' }],
        activities: p.activities.length
          ? p.activities
          : [{ code: '', type: 3, description: '', quantity: 1, net: 0, ordering_clinician_id: '' }],
        clinical_narrative: p.clinical_narrative ?? '',
        chief_complaint: p.chief_complaint ?? '',
        symptom_duration_days: p.symptom_duration_days
          ? String(p.symptom_duration_days)
          : '',
        attachments: p.attachments,
      })
      setXmlWarnings(data.warnings)
      setXmlNotice(
        `Loaded ${p.diagnoses.length} diagnos${p.diagnoses.length === 1 ? 'is' : 'es'} and ${p.activities.length} activit${p.activities.length === 1 ? 'y' : 'ies'} from XML. Review and complete missing fields before submitting.`,
      )
      setMode('manual')
    },
  })

  function handleParseXml() {
    if (!xmlText.trim()) return
    setXmlWarnings([])
    setXmlNotice(null)
    parseMutation.mutate(xmlText)
  }

  async function handleXmlFile(file: File) {
    const text = await file.text()
    setXmlText(text)
  }

  function patch(partial: Partial<FormState>) {
    setForm((f) => ({ ...f, ...partial }))
  }
  function patchMember(partial: Partial<FormState['member']>) {
    setForm((f) => ({ ...f, member: { ...f.member, ...partial } }))
  }
  function patchPolicy(partial: Partial<FormState['policy']>) {
    setForm((f) => ({ ...f, policy: { ...f.policy, ...partial } }))
  }
  function patchProvider(partial: Partial<FormState['provider']>) {
    setForm((f) => ({ ...f, provider: { ...f.provider, ...partial } }))
  }

  function addDiagnosis() {
    setForm((f) => ({
      ...f,
      diagnoses: [...f.diagnoses, { type: 'secondary', code: '', description: '' }],
    }))
  }
  function removeDiagnosis(idx: number) {
    setForm((f) => ({ ...f, diagnoses: f.diagnoses.filter((_, i) => i !== idx) }))
  }
  function updateDiagnosis(idx: number, patch: Partial<SubmitDiagnosis>) {
    setForm((f) => ({
      ...f,
      diagnoses: f.diagnoses.map((d, i) => (i === idx ? { ...d, ...patch } : d)),
    }))
  }

  function addActivity() {
    setForm((f) => ({
      ...f,
      activities: [
        ...f.activities,
        { code: '', type: 3, description: '', quantity: 1, net: 0, ordering_clinician_id: '' },
      ],
    }))
  }
  function removeActivity(idx: number) {
    setForm((f) => ({ ...f, activities: f.activities.filter((_, i) => i !== idx) }))
  }
  function updateActivity(idx: number, patch: Partial<SubmitActivity>) {
    setForm((f) => ({
      ...f,
      activities: f.activities.map((a, i) => (i === idx ? { ...a, ...patch } : a)),
    }))
  }

  async function handleFiles(files: FileList | null) {
    if (!files || !files.length) return
    const newAttachments: SubmitAttachment[] = []
    for (const file of Array.from(files)) {
      try {
        const base64 = await readFileAsBase64(file)
        newAttachments.push({
          file_name: file.name,
          content_type: file.type || 'application/octet-stream',
          base64_content: base64,
        })
      } catch (err) {
        console.error(err)
      }
    }
    setForm((f) => ({ ...f, attachments: [...f.attachments, ...newAttachments] }))
  }

  function removeAttachment(idx: number) {
    setForm((f) => ({ ...f, attachments: f.attachments.filter((_, i) => i !== idx) }))
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setValidationError(null)
    const err = validate(form)
    if (err) {
      setValidationError(err)
      return
    }
    mutation.mutate(buildPayload(form))
  }

  // Success state
  if (mutation.isSuccess && mutation.data) {
    return (
      <div className="px-8 py-8 max-w-3xl mx-auto">
        <div className="rounded-2xl border border-[#7BC4B8]/30 bg-[#7BC4B8]/[0.06] p-8">
          <div className="flex items-center gap-3 mb-4">
            <div className="w-10 h-10 rounded-full bg-[#7BC4B8]/15 border border-[#7BC4B8]/30 flex items-center justify-center">
              <CheckCircle2 size={18} className="text-[#7BC4B8]" />
            </div>
            <div>
              <h2
                className="font-display font-extralight text-2xl text-white"
                style={{ letterSpacing: '-0.02em' }}
              >
                Submission received
              </h2>
              <p className="text-sm text-white/50 mt-0.5">
                Status: <span className="text-[#7BC4B8] font-medium">{mutation.data.status}</span>
              </p>
            </div>
          </div>

          <div className="rounded-lg bg-white/[0.04] border border-white/[0.07] p-4 mb-5">
            <p className="text-xs text-white/40 mb-1">Request ID</p>
            <p className="font-mono text-sm text-white/85 break-all">{mutation.data.id}</p>
          </div>

          <p className="text-sm text-white/55 mb-5">
            The request has been queued for AI assessment. It will appear on the reviewer queue once the
            pipeline completes intake, eligibility, and clinical evaluation.
          </p>

          <div className="flex items-center gap-3">
            <button
              onClick={() => router.push(`/queue/${mutation.data!.id}`)}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-[#7BC4B8]/15 text-[#7BC4B8] border border-[#7BC4B8]/30 text-sm font-medium hover:bg-[#7BC4B8]/25 transition-all"
            >
              View case
              <ArrowRight size={14} />
            </button>
            <button
              onClick={() => {
                setForm(INITIAL)
                mutation.reset()
              }}
              className="px-4 py-2.5 rounded-lg border border-white/[0.1] text-sm text-white/55 hover:bg-white/[0.05] hover:text-white/80 transition-all"
            >
              Submit another
            </button>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="px-8 py-8 max-w-5xl mx-auto">
      {/* Header */}
      <div className="mb-6">
        <h1
          className="font-display font-extralight text-3xl text-white"
          style={{ letterSpacing: '-0.02em' }}
        >
          Submit Prior Authorisation
        </h1>
        <p className="text-white/40 text-sm mt-1">
          Pilot submission form — fields mirror the PriorRequest schema. The request enters the
          standard pipeline (intake → eligibility → AI clinical review) on submit.
        </p>
      </div>

      {/* Mode tabs */}
      <div className="mb-6 inline-flex items-center gap-1 p-1 rounded-lg border border-white/[0.07] bg-white/[0.03]">
        <button
          type="button"
          onClick={() => setMode('manual')}
          className={cn(
            'inline-flex items-center gap-2 px-4 py-1.5 rounded-md text-sm transition-all',
            mode === 'manual'
              ? 'bg-[#7BC4B8]/20 text-[#7BC4B8] border border-[#7BC4B8]/30'
              : 'text-white/45 border border-transparent hover:text-white/70',
          )}
        >
          <Pencil size={13} /> Manual entry
        </button>
        <button
          type="button"
          onClick={() => setMode('xml')}
          className={cn(
            'inline-flex items-center gap-2 px-4 py-1.5 rounded-md text-sm transition-all',
            mode === 'xml'
              ? 'bg-[#7BC4B8]/20 text-[#7BC4B8] border border-[#7BC4B8]/30'
              : 'text-white/45 border border-transparent hover:text-white/70',
          )}
        >
          <FileCode size={13} /> XML upload
        </button>
      </div>

      {/* XML notice (shown after a successful parse, on manual tab) */}
      {mode === 'manual' && xmlNotice && (
        <div className="mb-4 flex items-start gap-2 px-4 py-3 rounded-lg bg-[#7BC4B8]/[0.06] border border-[#7BC4B8]/20">
          <Sparkles size={14} className="text-[#7BC4B8] shrink-0 mt-0.5" />
          <div className="flex-1">
            <p className="text-sm text-[#7BC4B8] font-medium">{xmlNotice}</p>
            {xmlWarnings.length > 0 && (
              <ul className="mt-1.5 space-y-0.5">
                {xmlWarnings.map((w, i) => (
                  <li key={i} className="text-xs text-white/45">
                    · {w}
                  </li>
                ))}
              </ul>
            )}
          </div>
          <button
            type="button"
            onClick={() => {
              setXmlNotice(null)
              setXmlWarnings([])
            }}
            className="text-white/35 hover:text-white/70 text-xs"
          >
            dismiss
          </button>
        </div>
      )}

      {/* ── XML upload panel ──────────────────────────────────────────────── */}
      {mode === 'xml' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <div className="lg:col-span-2 space-y-4">
            <FormCard
              title="XML envelope"
              hint="Paste a PriorRequest XML envelope below or drop a file. Fields will be extracted and you can review them in Manual entry before submitting."
            >
              <label className="block rounded-lg border-2 border-dashed border-white/[0.12] hover:border-white/20 hover:bg-white/[0.03] px-5 py-5 text-center cursor-pointer transition-colors mb-3">
                <input
                  type="file"
                  accept=".xml,text/xml,application/xml"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0]
                    if (f) handleXmlFile(f)
                  }}
                />
                <Upload size={16} className="mx-auto mb-1.5 text-white/25" />
                <p className="text-sm text-white/40 font-medium">Drop or pick an XML file</p>
                <p className="text-xs text-white/20 mt-0.5">Or paste XML below</p>
              </label>

              <textarea
                rows={18}
                value={xmlText}
                onChange={(e) => setXmlText(e.target.value)}
                placeholder={`<PriorRequest>\n  <Header>\n    <SenderID>DHA-F-0001234</SenderID>\n    <ReceiverID>INS-001</ReceiverID>\n    ...\n  </Header>\n  <Authorization>\n    <ID>AUTH-XXX</ID>\n    <Type>authorization</Type>\n    <MemberID>...</MemberID>\n    <Diagnosis>...</Diagnosis>\n    <Activity>...</Activity>\n  </Authorization>\n</PriorRequest>`}
                className={cn(
                  inputCls,
                  'font-mono text-xs leading-relaxed resize-y',
                )}
              />

              {parseMutation.isError && (
                <div className="mt-3 flex items-start gap-2 px-3 py-2.5 bg-red-500/10 border border-red-500/20 rounded-lg">
                  <AlertTriangle size={13} className="text-red-400 shrink-0 mt-0.5" />
                  <p className="text-xs text-red-400">
                    {(parseMutation.error as Error).message}
                  </p>
                </div>
              )}

              <div className="flex items-center gap-2 mt-3">
                <button
                  type="button"
                  onClick={handleParseXml}
                  disabled={!xmlText.trim() || parseMutation.isPending}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#7BC4B8]/15 text-[#7BC4B8] border border-[#7BC4B8]/30 text-sm font-medium hover:bg-[#7BC4B8]/25 disabled:opacity-40 transition-all"
                >
                  <Sparkles size={13} />
                  {parseMutation.isPending ? 'Parsing…' : 'Parse XML'}
                </button>
                {xmlText && (
                  <button
                    type="button"
                    onClick={() => setXmlText('')}
                    className="px-4 py-2 rounded-lg border border-white/[0.09] text-sm text-white/55 hover:bg-white/[0.05] hover:text-white/80 transition-all"
                  >
                    Clear
                  </button>
                )}
              </div>
            </FormCard>
          </div>

          <div className="space-y-4">
            <div className="rounded-xl border border-white/[0.07] bg-white/[0.04] p-5">
              <p className="text-xs uppercase tracking-wider text-[#7BC4B8]/80 font-medium mb-2">
                What gets extracted
              </p>
              <ul className="space-y-1.5 text-xs text-white/45">
                <li>· Member ID, Emirates ID</li>
                <li>· Payer ID, encounter type & facility</li>
                <li>· Diagnoses (ICD-10) with type</li>
                <li>· Activities (CPT/HCPCS/drug) with quantities & net</li>
                <li>· Ordering clinician licences</li>
                <li>· Resubmission type (correction / complaint)</li>
                <li>· Base64 attachments on activities</li>
              </ul>
              <p className="text-[11px] text-white/25 mt-3 leading-relaxed">
                The XML envelope carries identifiers but not human-readable names
                (member name, facility name, policy package). In production those
                are resolved via eligibility lookup; for the pilot you'll fill them
                in on the Manual entry tab after parsing.
              </p>
            </div>
          </div>
        </div>
      )}

      {/* ── Manual entry form ─────────────────────────────────────────────── */}
      {mode === 'manual' && (
      <form onSubmit={handleSubmit} className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* ── Left column ─────────────────────────────────────────────────── */}
        <div className="lg:col-span-2 space-y-4">
          {/* Member */}
          <FormCard title="Member" hint="Patient identification as printed on insurance card">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              <Field label="Member ID" required>
                <input
                  className={inputCls}
                  value={form.member.member_id}
                  onChange={(e) => patchMember({ member_id: e.target.value })}
                  placeholder="e.g. AXA-1234567"
                />
              </Field>
              <Field label="Emirates ID" required>
                <input
                  className={inputCls}
                  value={form.member.emirates_id}
                  onChange={(e) => patchMember({ emirates_id: e.target.value })}
                  placeholder="784-XXXX-XXXXXXX-X"
                />
              </Field>
              <Field label="First name" required>
                <input
                  className={inputCls}
                  value={form.member.first_name}
                  onChange={(e) => patchMember({ first_name: e.target.value })}
                />
              </Field>
              <Field label="Last name" required>
                <input
                  className={inputCls}
                  value={form.member.last_name}
                  onChange={(e) => patchMember({ last_name: e.target.value })}
                />
              </Field>
              <Field label="Date of birth">
                <input
                  type="date"
                  className={cn(inputCls, '[color-scheme:dark]')}
                  value={form.member.birth_date}
                  onChange={(e) => patchMember({ birth_date: e.target.value })}
                />
              </Field>
              <Field label="Gender">
                <select
                  className={inputCls}
                  value={form.member.gender}
                  onChange={(e) => patchMember({ gender: e.target.value as 'male' | 'female' | '' })}
                >
                  <option value="">—</option>
                  <option value="male">Male</option>
                  <option value="female">Female</option>
                </select>
              </Field>
              <Field label="Nationality">
                <input
                  className={inputCls}
                  value={form.member.nationality}
                  onChange={(e) => patchMember({ nationality: e.target.value })}
                  placeholder="UAE / IND / EGY …"
                />
              </Field>
            </div>
          </FormCard>

          {/* Encounter */}
          <FormCard title="Encounter" hint="Where and how care is being delivered">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <Field label="Authorisation type" required>
                <select
                  className={inputCls}
                  value={form.authorization_type}
                  onChange={(e) => patch({ authorization_type: e.target.value as AuthorizationType })}
                >
                  <option value="authorization">Authorisation</option>
                  <option value="prescription">Prescription</option>
                  <option value="cancellation">Cancellation</option>
                </select>
              </Field>
              <Field label="Encounter type" required>
                <select
                  className={inputCls}
                  value={form.encounter_type}
                  onChange={(e) => patch({ encounter_type: parseInt(e.target.value) as EncounterType })}
                >
                  {Object.entries(ENCOUNTER_LABELS).map(([k, v]) => (
                    <option key={k} value={k}>
                      {k} · {v}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Encounter facility ID" hint="Optional: defaults to provider sender ID">
                <input
                  className={inputCls}
                  value={form.encounter_facility_id}
                  onChange={(e) => patch({ encounter_facility_id: e.target.value })}
                  placeholder="DHA-F-XXXXXX"
                />
              </Field>
            </div>
            <label className="flex items-center gap-2.5 mt-4 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={form.is_complaint}
                onChange={(e) => patch({ is_complaint: e.target.checked })}
                className="w-3.5 h-3.5 accent-[#7BC4B8]"
              />
              <span className="text-sm text-white/65">
                Mark as <span className="text-amber-400">complaint resubmission</span>
                <span className="text-white/35"> · 24h SLA</span>
              </span>
            </label>
          </FormCard>

          {/* Diagnoses */}
          <FormCard title="Diagnoses" hint="ICD-10-CM codes — first row is the principal diagnosis">
            <div className="space-y-2.5">
              {form.diagnoses.map((dx, i) => (
                <div
                  key={i}
                  className="grid grid-cols-12 gap-2 items-end"
                >
                  <div className="col-span-3">
                    <Field label={i === 0 ? 'Type' : ''}>
                      <select
                        className={inputCls}
                        value={dx.type}
                        onChange={(e) =>
                          updateDiagnosis(i, {
                            type: e.target.value as 'principal' | 'secondary' | 'admitting',
                          })
                        }
                      >
                        <option value="principal">Principal</option>
                        <option value="secondary">Secondary</option>
                        <option value="admitting">Admitting</option>
                      </select>
                    </Field>
                  </div>
                  <div className="col-span-3">
                    <Field label={i === 0 ? 'ICD-10 code' : ''}>
                      <input
                        className={cn(inputCls, 'font-mono uppercase')}
                        value={dx.code}
                        onChange={(e) => updateDiagnosis(i, { code: e.target.value.toUpperCase() })}
                        placeholder="E11.9"
                      />
                    </Field>
                  </div>
                  <div className="col-span-5">
                    <Field label={i === 0 ? 'Description' : ''}>
                      <input
                        className={inputCls}
                        value={dx.description ?? ''}
                        onChange={(e) => updateDiagnosis(i, { description: e.target.value })}
                        placeholder="Type 2 diabetes mellitus without complications"
                      />
                    </Field>
                  </div>
                  <div className="col-span-1">
                    {form.diagnoses.length > 1 && (
                      <button
                        type="button"
                        onClick={() => removeDiagnosis(i)}
                        className="w-full h-[34px] rounded-lg border border-white/[0.07] text-white/40 hover:bg-red-500/10 hover:border-red-500/30 hover:text-red-400 transition-all flex items-center justify-center"
                        aria-label="Remove diagnosis"
                      >
                        <Trash2 size={13} />
                      </button>
                    )}
                  </div>
                </div>
              ))}
              <button
                type="button"
                onClick={addDiagnosis}
                className="inline-flex items-center gap-1.5 mt-2 px-3 py-1.5 rounded-lg border border-dashed border-white/[0.12] text-xs text-white/45 hover:bg-white/[0.04] hover:text-white/70 hover:border-white/[0.2] transition-all"
              >
                <Plus size={12} /> Add diagnosis
              </button>
            </div>
          </FormCard>

          {/* Activities */}
          <FormCard title="Activities" hint="Procedures, drugs, services being requested">
            <div className="space-y-3">
              {form.activities.map((a, i) => (
                <div
                  key={i}
                  className="rounded-lg border border-white/[0.05] bg-white/[0.02] p-3"
                >
                  <div className="grid grid-cols-12 gap-2">
                    <div className="col-span-3">
                      <Field label="Type">
                        <select
                          className={inputCls}
                          value={a.type}
                          onChange={(e) => updateActivity(i, { type: parseInt(e.target.value) })}
                        >
                          {Object.entries(ACTIVITY_TYPE_LABELS).map(([k, v]) => (
                            <option key={k} value={k}>
                              {k} · {v}
                            </option>
                          ))}
                        </select>
                      </Field>
                    </div>
                    <div className="col-span-3">
                      <Field label="Code">
                        <input
                          className={cn(inputCls, 'font-mono uppercase')}
                          value={a.code}
                          onChange={(e) => updateActivity(i, { code: e.target.value.toUpperCase() })}
                          placeholder="99213"
                        />
                      </Field>
                    </div>
                    <div className="col-span-6">
                      <Field label="Description">
                        <input
                          className={inputCls}
                          value={a.description ?? ''}
                          onChange={(e) => updateActivity(i, { description: e.target.value })}
                          placeholder="Office visit, established patient, low complexity"
                        />
                      </Field>
                    </div>
                    <div className="col-span-3">
                      <Field label="Quantity">
                        <input
                          type="number"
                          min={0}
                          step="0.5"
                          className={inputCls}
                          value={a.quantity}
                          onChange={(e) =>
                            updateActivity(i, { quantity: parseFloat(e.target.value) || 0 })
                          }
                        />
                      </Field>
                    </div>
                    <div className="col-span-3">
                      <Field label="Net amount (AED)">
                        <input
                          type="number"
                          min={0}
                          step="0.01"
                          className={inputCls}
                          value={a.net}
                          onChange={(e) =>
                            updateActivity(i, { net: parseFloat(e.target.value) || 0 })
                          }
                        />
                      </Field>
                    </div>
                    <div className="col-span-5">
                      <Field label="Ordering clinician (DHA/DoH)">
                        <input
                          className={cn(inputCls, 'font-mono')}
                          value={a.ordering_clinician_id ?? ''}
                          onChange={(e) =>
                            updateActivity(i, { ordering_clinician_id: e.target.value })
                          }
                          placeholder="DHA-P-0123456"
                        />
                      </Field>
                    </div>
                    <div className="col-span-1 flex items-end">
                      {form.activities.length > 1 && (
                        <button
                          type="button"
                          onClick={() => removeActivity(i)}
                          className="w-full h-[34px] rounded-lg border border-white/[0.07] text-white/40 hover:bg-red-500/10 hover:border-red-500/30 hover:text-red-400 transition-all flex items-center justify-center"
                          aria-label="Remove activity"
                        >
                          <Trash2 size={13} />
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              ))}
              <button
                type="button"
                onClick={addActivity}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-dashed border-white/[0.12] text-xs text-white/45 hover:bg-white/[0.04] hover:text-white/70 hover:border-white/[0.2] transition-all"
              >
                <Plus size={12} /> Add activity
              </button>
            </div>
          </FormCard>

          {/* Clinical narrative */}
          <FormCard
            title="Clinical context"
            hint="Free-text clinical narrative the AI will reason over (chief complaint, history, treatments tried)"
          >
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3 mb-3">
              <Field label="Chief complaint">
                <input
                  className={inputCls}
                  value={form.chief_complaint}
                  onChange={(e) => patch({ chief_complaint: e.target.value })}
                  placeholder="Lower back pain"
                />
              </Field>
              <Field label="Symptom duration (days)">
                <input
                  type="number"
                  min={0}
                  className={inputCls}
                  value={form.symptom_duration_days}
                  onChange={(e) => patch({ symptom_duration_days: e.target.value })}
                />
              </Field>
            </div>
            <Field label="Clinical narrative">
              <textarea
                rows={6}
                className={cn(inputCls, 'resize-y leading-relaxed')}
                value={form.clinical_narrative}
                onChange={(e) => patch({ clinical_narrative: e.target.value })}
                placeholder="Patient presents with persistent radicular lumbar pain unresponsive to 6 weeks of conservative management including NSAIDs and physical therapy. MRI requested to evaluate for disc herniation prior to surgical consultation."
              />
            </Field>
          </FormCard>

          {/* Attachments */}
          <FormCard
            title="Attachments"
            hint="PDFs of clinical notes, imaging reports, lab results — extracted text becomes evidence for the AI"
          >
            <label
              className="block rounded-lg border-2 border-dashed border-white/[0.12] hover:border-white/20 hover:bg-white/[0.03] px-5 py-6 text-center cursor-pointer transition-colors"
            >
              <input
                type="file"
                accept="application/pdf,image/*"
                multiple
                className="hidden"
                onChange={(e) => handleFiles(e.target.files)}
              />
              <Upload size={18} className="mx-auto mb-2 text-white/25" />
              <p className="text-sm text-white/40 font-medium">Click to attach files</p>
              <p className="text-xs text-white/20 mt-1">PDF or image · multi-select supported</p>
            </label>

            {form.attachments.length > 0 && (
              <ul className="mt-3 space-y-1.5">
                {form.attachments.map((att, i) => (
                  <li
                    key={i}
                    className="flex items-center justify-between gap-2 rounded-lg bg-white/[0.03] border border-white/[0.05] px-3 py-2"
                  >
                    <div className="flex items-center gap-2 min-w-0">
                      <FileText size={13} className="text-[#7BC4B8] shrink-0" />
                      <span className="text-xs text-white/75 truncate">{att.file_name}</span>
                      <span className="text-[10px] text-white/30 shrink-0">{att.content_type}</span>
                    </div>
                    <button
                      type="button"
                      onClick={() => removeAttachment(i)}
                      className="text-white/35 hover:text-red-400 transition-colors"
                      aria-label="Remove attachment"
                    >
                      <Trash2 size={13} />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </FormCard>
        </div>

        {/* ── Right column (sticky sidebar) ─────────────────────────────────── */}
        <div className="space-y-4">
          <div className="sticky top-4 space-y-4">
            {/* Payer */}
            <FormCard title="Payer / Policy">
              <div className="space-y-3">
                <Field label="Payer ID" required hint="Insurer Shafafiya identifier">
                  <input
                    className={inputCls}
                    value={form.policy.payer_id}
                    onChange={(e) => patchPolicy({ payer_id: e.target.value })}
                    placeholder="INS-001"
                  />
                </Field>
                <Field label="Package name">
                  <input
                    className={inputCls}
                    value={form.policy.package_name}
                    onChange={(e) => patchPolicy({ package_name: e.target.value })}
                    placeholder="Enhanced Plus"
                  />
                </Field>
                <Field label="Product type">
                  <select
                    className={inputCls}
                    value={form.policy.product_type}
                    onChange={(e) =>
                      patchPolicy({ product_type: e.target.value as 'basic' | 'enhanced' | 'vip' })
                    }
                  >
                    <option value="basic">Basic</option>
                    <option value="enhanced">Enhanced</option>
                    <option value="vip">VIP</option>
                  </select>
                </Field>
              </div>
            </FormCard>

            {/* Provider */}
            <FormCard title="Provider">
              <div className="space-y-3">
                <Field label="Sender ID" required hint="Facility license / Shafafiya sender ID">
                  <input
                    className={cn(inputCls, 'font-mono')}
                    value={form.provider.sender_id}
                    onChange={(e) => patchProvider({ sender_id: e.target.value })}
                    placeholder="DHA-F-0001234"
                  />
                </Field>
                <Field label="Facility name" required>
                  <input
                    className={inputCls}
                    value={form.provider.facility_name}
                    onChange={(e) => patchProvider({ facility_name: e.target.value })}
                    placeholder="ReClaim Medical Centre"
                  />
                </Field>
                <Field label="Facility type">
                  <select
                    className={inputCls}
                    value={form.provider.facility_type}
                    onChange={(e) => patchProvider({ facility_type: e.target.value })}
                  >
                    <option value="clinic">Clinic</option>
                    <option value="hospital">Hospital</option>
                    <option value="diagnostic_center">Diagnostic centre</option>
                    <option value="pharmacy">Pharmacy</option>
                  </select>
                </Field>
                <Field label="Emirate">
                  <select
                    className={inputCls}
                    value={form.provider.emirate}
                    onChange={(e) =>
                      patchProvider({ emirate: e.target.value as 'dubai' | 'abu_dhabi' })
                    }
                  >
                    <option value="dubai">Dubai</option>
                    <option value="abu_dhabi">Abu Dhabi</option>
                  </select>
                </Field>
              </div>
            </FormCard>

            {/* Submit */}
            <div className="rounded-xl border border-white/[0.07] bg-white/[0.04] p-5">
              {(validationError || mutation.isError) && (
                <div className="mb-3 flex items-start gap-2 px-3 py-2.5 bg-red-500/10 border border-red-500/20 rounded-lg">
                  <AlertTriangle size={13} className="text-red-400 shrink-0 mt-0.5" />
                  <p className="text-xs text-red-400">
                    {validationError ?? (mutation.error as Error)?.message}
                  </p>
                </div>
              )}
              <button
                type="submit"
                disabled={mutation.isPending}
                className="w-full py-2.5 rounded-lg bg-[#7BC4B8]/15 text-[#7BC4B8] border border-[#7BC4B8]/30 text-sm font-medium hover:bg-[#7BC4B8]/25 disabled:opacity-40 transition-all"
              >
                {mutation.isPending ? 'Submitting…' : 'Submit for review'}
              </button>
              <button
                type="button"
                onClick={() => router.push('/queue')}
                className="w-full mt-2 py-2.5 rounded-lg border border-white/[0.09] text-sm text-white/55 hover:bg-white/[0.05] hover:text-white/80 transition-all"
              >
                Cancel
              </button>
              <p className="text-[11px] text-white/25 mt-3 leading-relaxed">
                Submission enters the standard pipeline: intake normalisation → eligibility checks →
                multi-agent clinical review → reviewer queue.
              </p>
            </div>
          </div>
        </div>
      </form>
      )}
    </div>
  )
}
