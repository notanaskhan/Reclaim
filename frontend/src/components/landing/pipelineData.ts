/**
 * Reclaim — How It Works pipeline data
 *
 * Edit copy here without touching JSX. All strings are written for a marketing
 * audience: confident product nouns for stage names, plain language inside
 * descriptions and reviewer-panel content. No medical-coding jargon.
 */

export type StageState = 'idle' | 'active' | 'done';

export interface PipelineStage {
  id: 'ingest' | 'eligibility' | 'compliance' | 'criteria' | 'coverage' | 'decision';
  index: string;
  name: string;
  sublabel: string;
  short: string;
  durationMs: number;
  hero?: boolean;
  artifact: string;
}

export const PIPELINE_CASE = {
  id: 'PA-20250503-0142',
  patient: 'Khalid Al Zaabi',
  memberId: 'MBR-074178',
  payer: 'AXA',
  plan: 'Premium · Enhanced Network',
  provider: 'Cleveland Clinic Abu Dhabi',
  encounter: 'Inpatient',
  submitted: '03 May 2026 · 09:14 GST',
  primaryDx: 'Heart attack (STEMI), initial presentation',
  procedure: 'Coronary stent placement, single vessel',
  totalAed: 124000,
};

export const PIPELINE_STAGES: PipelineStage[] = [
  {
    id: 'ingest',
    index: '01',
    name: 'Ingestion',
    sublabel: 'Reading the claim',
    short: 'Pulling case details together',
    durationMs: 1800,
    artifact: 'Member, provider, diagnosis and procedure identified',
  },
  {
    id: 'eligibility',
    index: '02',
    name: 'Eligibility',
    sublabel: 'Checking coverage',
    short: 'Verifying the member is covered',
    durationMs: 2000,
    artifact: 'All eligibility checks passed',
  },
  {
    id: 'compliance',
    index: '03',
    name: 'Compliance',
    sublabel: 'Reviewing for coding issues',
    short: 'Looking for duplicates or coding gaps',
    durationMs: 2000,
    artifact: '1 minor advisory raised',
  },
  {
    id: 'criteria',
    index: '04',
    name: 'Medical evidence',
    sublabel: 'Weighing the clinical case',
    short: 'Matching evidence against criteria',
    durationMs: 3200,
    hero: true,
    artifact: '4 of 5 criteria met · 1 documentation gap',
  },
  {
    id: 'coverage',
    index: '05',
    name: 'Coverage check',
    sublabel: 'Calculating what’s payable',
    short: 'Applying benefit limits',
    durationMs: 2200,
    artifact: 'AED 118,400 payable of AED 124,000 billed',
  },
  {
    id: 'decision',
    index: '06',
    name: 'Decision',
    sublabel: 'Forming the recommendation',
    short: 'Putting the briefing together',
    durationMs: 1800,
    artifact: 'Approve with conditions · 92% confidence',
  },
];

export const TOTAL_MS = PIPELINE_STAGES.reduce((acc, s) => acc + s.durationMs, 0);

/* What each stage adds to the reviewer-console panel */
export const STAGE_ARTIFACTS = {
  ingest: {
    fields: [
      ['Reference', PIPELINE_CASE.id],
      ['Member', `${PIPELINE_CASE.patient} · ${PIPELINE_CASE.memberId}`],
      ['Payer', `${PIPELINE_CASE.payer} · ${PIPELINE_CASE.plan}`],
      ['Provider', PIPELINE_CASE.provider],
      ['Encounter', PIPELINE_CASE.encounter],
    ] as [string, string][],
    summary: [
      { kind: 'Diagnosis', label: PIPELINE_CASE.primaryDx },
      { kind: 'Procedure', label: PIPELINE_CASE.procedure },
    ],
  },

  eligibility: [
    { name: 'Policy active on the date of service', passed: true },
    { name: 'Provider in network and accredited', passed: true },
    { name: 'Annual benefit cap not exhausted', passed: true },
    { name: 'Pre-authorisation required for this procedure', passed: true },
  ],

  compliance: [
    { issue: 'Coding suggestion: add modifier for the affected artery', severity: 'advisory' as const },
  ],

  criteria: [
    {
      id: 'c1',
      text: 'Heart attack confirmed by ECG and blood markers',
      strength: 'met' as const,
      evidence: 'ST elevation seen on ECG; troponin levels rising on repeat test',
    },
    {
      id: 'c2',
      text: 'Treated within the recommended time window',
      strength: 'met' as const,
      evidence: 'Patient reached the cath lab 76 minutes after symptom onset (target: 90 min)',
    },
    {
      id: 'c3',
      text: 'Single-vessel disease confirmed',
      strength: 'met' as const,
      evidence: 'Angiography shows 99% blockage in one artery; others clear',
    },
    {
      id: 'c4',
      text: 'Antiplatelet medication plan in place',
      strength: 'met' as const,
      evidence: 'Aspirin given on admission; ongoing plan referenced in clinical note',
    },
    {
      id: 'c5',
      text: 'Signed patient consent on file',
      strength: 'gap' as const,
      evidence: 'Consent form was not attached to the submission',
    },
  ],

  coverage: [
    { label: 'Coronary stent', billed: 124000, allowed: 118400 },
    { label: 'Femoral access', billed: 0, allowed: 0, note: 'Bundled with main procedure' as string | undefined },
  ],

  decision: {
    recommendation: 'partial_auth' as const,
    confidence: 92,
    rationale:
      'Strong clinical case for the heart-attack pathway. Approve with conditions, pending the missing consent form. Coverage limited to the plan’s cardiac benefit cap.',
    flags: ['Consent form missing'],
    routing: 'Send to a reviewer',
    latencyMs: 8420,
  },
};
