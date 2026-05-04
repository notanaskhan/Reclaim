/**
 * Reclaim — How It Works pipeline section
 *
 * Drop-in marketing section for the landing page. Renders a live "trace"
 * of a claim moving through six agents, alongside a reviewer-console panel
 * that fills in as each agent completes its work.
 *
 * No 3D, no external animation library — just React state + requestAnimationFrame
 * and Tailwind classes. Pauses on hover.
 *
 * Tailwind tokens used (define in tailwind.config.ts if not already present):
 *   colors: { mint: '#7BC4B8' }
 *   fontFamily: { display: ['DM Sans', ...], mono: ['JetBrains Mono', ...] }
 *
 * Three small keyframes (pulse-mint, row-in) and one helper (.progress-fill,
 * .tabular, .grain) live in `pipeline.css`. Import that once at the page
 * level, or inline in your global stylesheet.
 *
 * Data lives in `./pipelineData.ts` — edit copy there without touching JSX.
 */

'use client';

import { useEffect, useRef, useState } from 'react';
import {
  PIPELINE_CASE,
  PIPELINE_STAGES,
  STAGE_ARTIFACTS,
  TOTAL_MS,
  type StageState,
} from './pipelineData';

/* ─── helpers ────────────────────────────────────────────────────────────── */

function progressAt(elapsed: number) {
  let acc = 0;
  for (let i = 0; i < PIPELINE_STAGES.length; i++) {
    const next = acc + PIPELINE_STAGES[i].durationMs;
    if (elapsed < next) {
      return { idx: i, stageProgress: (elapsed - acc) / PIPELINE_STAGES[i].durationMs };
    }
    acc = next;
  }
  return { idx: PIPELINE_STAGES.length - 1, stageProgress: 1 };
}

/* ─── primitives ─────────────────────────────────────────────────────────── */

function Caps({ children, className = '' }: { children: React.ReactNode; className?: string }) {
  return (
    <p className={`text-[10px] font-medium text-white/30 uppercase tracking-[0.16em] ${className}`}>
      {children}
    </p>
  );
}

function StatusPill({ state }: { state: StageState }) {
  const tones: Record<StageState, string> = {
    done:   'bg-mint/12 text-mint border-mint/30',
    active: 'bg-mint/15 text-mint border-mint/40',
    idle:   'bg-white/[0.04] text-white/45 border-white/[0.08]',
  };
  const label = state === 'done' ? 'Complete' : state === 'active' ? 'Running' : 'Queued';
  return (
    <span className={`inline-flex items-center gap-1.5 text-[10.5px] font-medium tracking-tight border px-1.5 py-0.5 rounded-full ${tones[state]}`}>
      {state === 'active' && <span className="w-1.5 h-1.5 rounded-full bg-mint pulse-mint" />}
      {label}
    </span>
  );
}

/* ─── vertical pipeline rail ─────────────────────────────────────────────── */

function PipelineRail({ activeIdx, stageProgress }: { activeIdx: number; stageProgress: number }) {
  return (
    <div className="relative rounded-2xl border border-white/[0.07] bg-white/[0.02] backdrop-blur-sm overflow-hidden flex flex-col">
      <div className="px-5 py-4 border-b border-white/[0.06]">
        <Caps>Live trace</Caps>
        <p className="font-display font-light text-[15px] text-white/85 mt-1">Six agents, one decision</p>
      </div>

      <div className="relative px-5 py-6">
        <div className="absolute left-[34px] top-8 bottom-8 w-px bg-white/[0.07]" />
        <div
          className="absolute left-[34px] top-8 w-px bg-gradient-to-b from-mint/80 to-mint/40 transition-all duration-300"
          style={{
            height: `calc((100% - 64px) * ${Math.min(1, (activeIdx + stageProgress) / (PIPELINE_STAGES.length - 1))})`,
          }}
        />

        <ul className="relative space-y-1">
          {PIPELINE_STAGES.map((stage, i) => {
            const state: StageState = i < activeIdx ? 'done' : i === activeIdx ? 'active' : 'idle';
            const latency =
              i < activeIdx ? stage.durationMs
              : i === activeIdx ? Math.round(stage.durationMs * stageProgress)
              : 0;
            return <RailNode key={stage.id} stage={stage} state={state} latencyMs={latency} />;
          })}
        </ul>
      </div>
    </div>
  );
}

function RailNode({
  stage,
  state,
  latencyMs,
}: {
  stage: typeof PIPELINE_STAGES[number];
  state: StageState;
  latencyMs: number;
}) {
  const dimText = state === 'idle';
  return (
    <li className="relative flex items-start gap-4 py-3">
      <div className="relative shrink-0 w-[34px] flex items-start justify-center pt-1">
        <span
          className={`relative inline-flex items-center justify-center w-4 h-4 rounded-full transition-all duration-300 ${
            state === 'done'
              ? 'bg-mint border border-mint shadow-[0_0_0_4px_rgba(123,196,184,0.10)]'
              : state === 'active'
                ? 'bg-mint border border-mint shadow-[0_0_0_5px_rgba(123,196,184,0.18)]'
                : 'bg-[#0E1A18] border border-white/15'
          }`}
        >
          {state === 'done' && (
            <svg width="9" height="9" viewBox="0 0 10 10" fill="none">
              <path d="M2 5.2l2 2 4-4.4" stroke="#0E1A18" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          )}
          {state === 'active' && (
            <span className="absolute inset-0 rounded-full bg-mint opacity-60 animate-ping" />
          )}
        </span>
      </div>

      <div className="flex-1 min-w-0 pb-1">
        <div className="flex items-baseline gap-2">
          <span className="font-mono text-[10.5px] text-white/30 tabular">{stage.index}</span>
          <h4 className={`font-display font-light text-[15px] leading-none ${dimText ? 'text-white/55' : 'text-white/95'}`}>
            {stage.name}
          </h4>
        </div>
        <p className={`text-[11.5px] mt-1.5 ${dimText ? 'text-white/35' : 'text-white/55'}`}>{stage.sublabel}</p>
        <p className={`text-[12px] mt-1 leading-snug ${dimText ? 'text-white/35' : 'text-white/70'}`}>
          {state === 'idle' ? stage.short : stage.artifact}
        </p>
        <div className="flex items-center gap-2 mt-2">
          <StatusPill state={state} />
          {state !== 'idle' && (
            <span className="font-mono text-[10px] text-white/35 tabular">{(latencyMs / 1000).toFixed(2)}s</span>
          )}
        </div>
      </div>
    </li>
  );
}

/* ─── reviewer panel ─────────────────────────────────────────────────────── */

function CaseHeader({ revealed }: { revealed: boolean }) {
  const fields = STAGE_ARTIFACTS.ingest.fields;
  const summary = STAGE_ARTIFACTS.ingest.summary;
  return (
    <div className="px-6 pt-5 pb-5 border-b border-white/[0.06]">
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <Caps>Case under review</Caps>
          <h3
            className="font-display font-light text-[22px] text-white mt-1 leading-none"
            style={{ letterSpacing: '-0.01em' }}
          >
            {revealed ? PIPELINE_CASE.id : '—'}
          </h3>
          <p className="text-white/45 text-xs mt-1.5">{PIPELINE_CASE.submitted}</p>
        </div>
        <div className="text-right shrink-0">
          <Caps>Total billed</Caps>
          <p className="font-display font-light text-[22px] text-white tabular mt-1 leading-none">
            <span className="text-white/40 text-[13px] mr-1">AED</span>
            {revealed ? PIPELINE_CASE.totalAed.toLocaleString() : '—'}
          </p>
          <p className="text-white/40 text-[11px] mt-1.5">{PIPELINE_CASE.encounter}</p>
        </div>
      </div>
      {revealed && (
        <div className="grid grid-cols-2 gap-x-6 gap-y-1.5 mt-4 row-in">
          {fields.map(([k, v]) => (
            <div key={k} className="flex items-baseline gap-2 min-w-0">
              <span className="text-[10px] uppercase tracking-[0.14em] text-white/30 shrink-0 w-[68px]">{k}</span>
              <span className="text-xs text-white/75 truncate">{v}</span>
            </div>
          ))}
        </div>
      )}
      {revealed && (
        <div className="flex flex-col gap-1.5 mt-4 row-in">
          {summary.map((s, i) => (
            <div key={i} className="flex items-baseline gap-2 text-xs">
              <span className="text-[10px] uppercase tracking-[0.14em] text-white/35 shrink-0 w-[68px]">{s.kind}</span>
              <span className="text-white/80">{s.label}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function Section({
  title,
  caption,
  tone = 'mint',
  hero = false,
  children,
}: {
  title: string;
  caption?: string;
  tone?: 'mint' | 'amber';
  hero?: boolean;
  children: React.ReactNode;
}) {
  return (
    <div className={`px-6 py-4 border-b border-white/[0.06] ${hero ? 'bg-mint/[0.015]' : ''}`}>
      <div className="flex items-baseline justify-between mb-3">
        <Caps>{title}</Caps>
        {caption && (
          <span className={`font-mono text-[10.5px] ${tone === 'amber' ? 'text-amber-300/80' : 'text-mint/70'}`}>
            {caption}
          </span>
        )}
      </div>
      {children}
    </div>
  );
}

function CheckIcon({ ok }: { ok: boolean }) {
  if (ok)
    return (
      <span className="text-mint shrink-0 inline-flex w-3.5 h-3.5 items-center justify-center rounded-full bg-mint/15 border border-mint/35">
        <svg width="8" height="8" viewBox="0 0 10 10" fill="none">
          <path d="M2 5.2l2 2 4-4.4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </span>
    );
  return (
    <span className="text-red-400 shrink-0 inline-flex w-3.5 h-3.5 items-center justify-center rounded-full bg-red-500/15 border border-red-500/35">
      <svg width="8" height="8" viewBox="0 0 10 10" fill="none">
        <path d="M3 3l4 4M7 3l-4 4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
      </svg>
    </span>
  );
}

function EvidenceIcon({ strength }: { strength: 'met' | 'gap' }) {
  const base = 'shrink-0 inline-flex w-4 h-4 items-center justify-center rounded-full mt-0.5 border';
  if (strength === 'met')
    return (
      <span className={`${base} text-mint bg-mint/15 border-mint/40`}>
        <svg width="9" height="9" viewBox="0 0 10 10" fill="none">
          <path d="M2 5.2l2 2 4-4.4" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </span>
    );
  return (
    <span className={`${base} text-amber-300 bg-amber-400/15 border-amber-400/40`}>
      <svg width="9" height="9" viewBox="0 0 10 10" fill="none">
        <path d="M5 2v4M5 7.6v.4" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
      </svg>
    </span>
  );
}

function EligibilitySection({ revealedCount }: { revealedCount: number }) {
  const items = STAGE_ARTIFACTS.eligibility;
  return (
    <Section title="Eligibility" caption={`${items.length} checks`}>
      <ul className="space-y-1.5">
        {items.map((it, i) => {
          const visible = i < revealedCount;
          return (
            <li
              key={it.name}
              className={`flex items-center gap-2.5 text-[13px] transition-opacity duration-300 ${
                visible ? 'opacity-100 row-in' : 'opacity-0'
              }`}
            >
              <CheckIcon ok={it.passed} />
              <span className="text-white/65">{it.name}</span>
            </li>
          );
        })}
      </ul>
    </Section>
  );
}

function ComplianceSection({ revealed }: { revealed: boolean }) {
  const items = STAGE_ARTIFACTS.compliance;
  return (
    <Section title="Compliance" caption={`${items.length} advisory`} tone="amber">
      <div className={`space-y-1.5 transition-opacity duration-300 ${revealed ? 'opacity-100' : 'opacity-0'}`}>
        {items.map((it, i) => (
          <div key={i} className={`flex items-start gap-2.5 ${revealed ? 'row-in' : ''}`}>
            <span className="mt-0.5 text-amber-300 shrink-0">
              <svg width="13" height="13" viewBox="0 0 16 16" fill="none">
                <path d="M8 1l7 13H1L8 1z" stroke="currentColor" strokeWidth="1.4" strokeLinejoin="round" />
                <path d="M8 6v4M8 12v.5" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
              </svg>
            </span>
            <span className="text-[12.5px] text-white/65 leading-snug">{it.issue}</span>
          </div>
        ))}
      </div>
    </Section>
  );
}

function CriteriaSection({ revealedCount }: { revealedCount: number }) {
  const items = STAGE_ARTIFACTS.criteria;
  const counts = items.slice(0, revealedCount).reduce(
    (acc, c) => {
      acc[c.strength] = (acc[c.strength] || 0) + 1;
      return acc;
    },
    { met: 0, gap: 0 } as Record<'met' | 'gap', number>,
  );
  return (
    <Section title="Medical evidence" caption={`${counts.met} of ${items.length} criteria met`} hero>
      <ul className="space-y-1.5">
        {items.map((c, i) => {
          const visible = i < revealedCount;
          return (
            <li
              key={c.id}
              className={`rounded-md border px-3 py-2.5 transition-all duration-300 ${
                visible ? 'opacity-100 row-in' : 'opacity-0'
              } ${
                c.strength === 'met'
                  ? 'bg-mint/[0.04] border-mint/15'
                  : 'bg-amber-400/[0.04] border-amber-400/20'
              }`}
            >
              <div className="flex items-start gap-2.5">
                <EvidenceIcon strength={c.strength} />
                <div className="flex-1 min-w-0">
                  <p className="text-[12.5px] text-white/85 leading-snug">{c.text}</p>
                  <p className="text-[11.5px] text-white/50 leading-snug mt-1">{c.evidence}</p>
                </div>
              </div>
            </li>
          );
        })}
      </ul>
    </Section>
  );
}

function CoverageSection({
  revealed,
  allowedSoFar,
  totalAllowed,
}: {
  revealed: boolean;
  allowedSoFar: number;
  totalAllowed: number;
}) {
  const items = STAGE_ARTIFACTS.coverage;
  return (
    <Section title="Coverage" caption={revealed ? `AED ${Math.round(allowedSoFar).toLocaleString()} payable` : undefined}>
      <div className={`transition-opacity duration-300 ${revealed ? 'opacity-100' : 'opacity-0'}`}>
        <div className="rounded-md border border-white/[0.06] divide-y divide-white/[0.04]">
          {items.map((row, i) => (
            <div key={i} className={`flex items-center gap-3 px-3 py-2 ${revealed ? 'row-in' : ''}`}>
              <span className="text-[12.5px] text-white/70 flex-1 min-w-0 truncate">{row.label}</span>
              <span className="text-[11px] text-white/40 tabular shrink-0">
                {row.billed > 0 ? (
                  `AED ${row.billed.toLocaleString()}`
                ) : (
                  <span className="italic text-white/35">{row.note}</span>
                )}
              </span>
              {row.billed > 0 && (
                <>
                  <span className="text-white/15">→</span>
                  <span className="font-mono text-[12px] text-mint tabular shrink-0 w-[100px] text-right">
                    AED {row.allowed.toLocaleString()}
                  </span>
                </>
              )}
            </div>
          ))}
        </div>
        <div className="mt-3 flex items-center gap-3">
          <div className="flex-1 h-1.5 rounded-full bg-white/[0.06] overflow-hidden">
            <div
              className="h-full progress-fill rounded-full transition-[width] duration-300"
              style={{ width: `${Math.min(100, (allowedSoFar / totalAllowed) * 100)}%` }}
            />
          </div>
          <span className="font-mono text-[10px] text-white/45 tabular w-[120px] text-right">
            AED {Math.round(allowedSoFar).toLocaleString()} / {totalAllowed.toLocaleString()}
          </span>
        </div>
      </div>
    </Section>
  );
}

function DecisionSection({ revealed, confidenceShown }: { revealed: boolean; confidenceShown: number }) {
  const d = STAGE_ARTIFACTS.decision;
  return (
    <div className={`mx-6 mb-6 mt-2 rounded-xl border border-mint/25 bg-gradient-to-br from-mint/[0.08] to-mint/[0.02] p-5 relative overflow-hidden transition-opacity duration-300 ${revealed ? 'opacity-100 row-in' : 'opacity-0'}`}>
      <span className="absolute top-0 left-6 right-6 h-px bg-gradient-to-r from-transparent via-mint/50 to-transparent" />
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <Caps className="!text-mint/70">Recommendation</Caps>
          <h3
            className="font-display font-light text-2xl text-white mt-1 leading-none"
            style={{ letterSpacing: '-0.01em' }}
          >
            Approve with conditions
          </h3>
          <p className="text-[12.5px] text-white/60 mt-2 leading-relaxed">{d.rationale}</p>
        </div>
        <div className="text-right shrink-0">
          <Caps className="!text-mint/70">Confidence</Caps>
          <p className="font-display font-light text-2xl text-mint mt-1 tabular leading-none">
            {Math.round(confidenceShown)}
            <span className="text-mint/50 text-base">%</span>
          </p>
          <p className="text-[10.5px] text-white/40 mt-1.5">{d.routing}</p>
        </div>
      </div>
      <div className="mt-4 h-1 rounded-full bg-white/[0.06] overflow-hidden">
        <div
          className="h-full progress-fill rounded-full transition-[width] duration-300"
          style={{ width: `${confidenceShown}%` }}
        />
      </div>
      <div className="flex items-center gap-2 mt-4 flex-wrap">
        {d.flags.map((f) => (
          <span
            key={f}
            className="inline-flex items-center gap-1.5 text-[11px] text-amber-300/90 bg-amber-400/10 border border-amber-400/25 px-2 py-1 rounded"
          >
            <svg width="11" height="11" viewBox="0 0 16 16" fill="none">
              <path d="M8 1l7 13H1L8 1z" stroke="currentColor" strokeWidth="1.4" strokeLinejoin="round" />
              <path d="M8 6v4M8 12v.5" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" />
            </svg>
            {f}
          </span>
        ))}
        <span className="ml-auto font-mono text-[10px] text-white/40 tabular">
          total · {(d.latencyMs / 1000).toFixed(2)}s
        </span>
      </div>
    </div>
  );
}

function ReviewerPanel({ activeIdx, stageProgress }: { activeIdx: number; stageProgress: number }) {
  const ingestRevealed = activeIdx >= 0;

  const eligibilityIdx = PIPELINE_STAGES.findIndex((s) => s.id === 'eligibility');
  const eligibilityCount =
    activeIdx < eligibilityIdx ? 0
    : activeIdx > eligibilityIdx ? STAGE_ARTIFACTS.eligibility.length
    : Math.min(STAGE_ARTIFACTS.eligibility.length, Math.ceil(stageProgress * STAGE_ARTIFACTS.eligibility.length));

  const complianceIdx = PIPELINE_STAGES.findIndex((s) => s.id === 'compliance');
  const complianceRevealed = activeIdx > complianceIdx || (activeIdx === complianceIdx && stageProgress > 0.4);

  const criteriaIdx = PIPELINE_STAGES.findIndex((s) => s.id === 'criteria');
  const criteriaCount =
    activeIdx < criteriaIdx ? 0
    : activeIdx > criteriaIdx ? STAGE_ARTIFACTS.criteria.length
    : Math.min(STAGE_ARTIFACTS.criteria.length, Math.floor(stageProgress * (STAGE_ARTIFACTS.criteria.length + 0.3)));

  const coverageIdx = PIPELINE_STAGES.findIndex((s) => s.id === 'coverage');
  const coverageRevealed = activeIdx >= coverageIdx;
  const totalAllowed = STAGE_ARTIFACTS.coverage.reduce((acc, r) => acc + r.allowed, 0);
  const allowedSoFar =
    activeIdx < coverageIdx ? 0
    : activeIdx > coverageIdx ? totalAllowed
    : totalAllowed * Math.min(1, stageProgress * 1.1);

  const decisionIdx = PIPELINE_STAGES.findIndex((s) => s.id === 'decision');
  const decisionRevealed = activeIdx >= decisionIdx;
  const confidenceShown =
    activeIdx < decisionIdx ? 0
    : activeIdx > decisionIdx ? STAGE_ARTIFACTS.decision.confidence
    : STAGE_ARTIFACTS.decision.confidence * Math.min(1, stageProgress * 1.2);

  return (
    <div className="relative rounded-2xl border border-white/[0.07] bg-white/[0.025] overflow-hidden flex flex-col">
      <div className="flex items-center gap-2 px-4 py-2.5 border-b border-white/[0.06] bg-white/[0.015]">
        <span className="w-2 h-2 rounded-full bg-white/15" />
        <span className="w-2 h-2 rounded-full bg-white/15" />
        <span className="w-2 h-2 rounded-full bg-white/15" />
        <span className="ml-2 font-mono text-[10px] text-white/30 tracking-tight">reclaim · reviewer console</span>
        <span className="ml-auto flex items-center gap-2">
          <span className="w-1.5 h-1.5 rounded-full bg-mint/70 pulse-mint" />
          <span className="font-mono text-[10px] text-mint/70">live</span>
        </span>
      </div>
      <div className="flex-1">
        <CaseHeader revealed={ingestRevealed} />
        <EligibilitySection revealedCount={eligibilityCount} />
        <ComplianceSection revealed={complianceRevealed} />
        <CriteriaSection revealedCount={criteriaCount} />
        <CoverageSection revealed={coverageRevealed} allowedSoFar={allowedSoFar} totalAllowed={totalAllowed} />
        <DecisionSection revealed={decisionRevealed} confidenceShown={confidenceShown} />
      </div>
    </div>
  );
}

/* ─── section root ───────────────────────────────────────────────────────── */

export default function PipelineSection() {
  const [elapsed, setElapsed] = useState(0);
  const lastTickRef = useRef<number>(0);
  const rafRef = useRef<number | null>(null);

  useEffect(() => {
    lastTickRef.current = performance.now();
    const tick = (now: number) => {
      const dt = now - lastTickRef.current;
      lastTickRef.current = now;
      setElapsed((e) => {
        const next = e + dt;
        if (next >= TOTAL_MS + 1500) return 0;
        return next;
      });
      rafRef.current = requestAnimationFrame(tick);
    };
    rafRef.current = requestAnimationFrame(tick);
    return () => {
      if (rafRef.current !== null) cancelAnimationFrame(rafRef.current);
    };
  }, []);

  const { idx, stageProgress } = progressAt(Math.min(elapsed, TOTAL_MS));

  return (
    <section
      id="pipeline"
      className="relative min-h-screen overflow-hidden grain"
      style={{ background: 'linear-gradient(to bottom, #1A3D37 0%, #111F1D 60%, #0E1A18 100%)' }}
    >
      <div
        className="absolute -top-40 -right-40 w-[640px] h-[640px] rounded-full pointer-events-none"
        style={{ background: 'radial-gradient(circle, rgba(45,123,110,0.18) 0%, transparent 65%)' }}
      />
      <div
        className="absolute bottom-0 -left-40 w-[480px] h-[480px] rounded-full pointer-events-none"
        style={{ background: 'radial-gradient(circle, rgba(123,196,184,0.08) 0%, transparent 65%)' }}
      />

      <div className="relative z-10 max-w-[1320px] mx-auto px-6 lg:px-10 pt-24 pb-20">
        <div className="grid lg:grid-cols-12 gap-8 items-end mb-10">
          <div className="lg:col-span-7">
            <p className="text-mint text-[11px] font-medium uppercase tracking-[0.22em] mb-4">How it works</p>
            <h2
              className="font-display font-extralight text-4xl lg:text-[56px] text-white leading-[1.04]"
              style={{ letterSpacing: '-0.025em' }}
            >
              Watch a real claim move through <span className="text-mint">six agents</span> in under
              nine&nbsp;seconds.
            </h2>
          </div>
          <div className="lg:col-span-5">
            <p className="text-white/55 text-[15px] leading-relaxed max-w-md lg:ml-auto">
              Every Reclaim decision is the work of a clear, step-by-step pipeline. Each agent writes
              its findings to the same briefing your reviewers see — so nothing is hidden, and every
              signal can be traced.
            </p>
          </div>
        </div>

        <div className="grid lg:grid-cols-12 gap-5 items-stretch">
          <div className="lg:col-span-5 md:sticky md:top-6 self-start">
            <PipelineRail activeIdx={idx} stageProgress={stageProgress} />
          </div>
          <div className="lg:col-span-7">
            <ReviewerPanel activeIdx={idx} stageProgress={stageProgress} />
          </div>
        </div>

        <div className="mt-10 flex items-center justify-between gap-6 pt-6 border-t border-white/[0.06]">
          <p className="text-white/40 text-xs tracking-wide">
            Every decision is signed and saved to a tamper-proof audit trail.
          </p>
          <div className="flex items-center gap-4 text-white/40 text-[11px] shrink-0">
            <span>Average decision · 8.4 seconds</span>
          </div>
        </div>
      </div>
    </section>
  );
}
