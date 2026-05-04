'use client'

import { useRef } from 'react'
import { motion, useInView } from 'framer-motion'
import DatabaseWithRestApi from '@/components/ui/database-with-rest-api'
import { NumberTicker } from '@/components/ui/number-ticker'
import { HyperText } from '@/components/ui/hyper-text'

const FEATURES = [
  {
    icon: (
      <svg width="16" height="16" viewBox="0 0 20 20" fill="none">
        <path d="M3 5h14M3 10h10M3 15h7" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      </svg>
    ),
    title: 'Shafafiya Integration',
    body: 'Native SOAP connector ingests prior-auth requests directly from the DoH Shafafiya portal — no manual data entry.',
  },
  {
    icon: (
      <svg width="16" height="16" viewBox="0 0 20 20" fill="none">
        <path d="M10 2L4 6v8l6 4 6-4V6l-6-4z" stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" />
        <path d="M10 10l4-2.5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
      </svg>
    ),
    title: 'Multi-Agent AI Pipeline',
    body: 'Five specialised agents run in parallel — code validation, documentation review, clinical reasoning, coverage, and decision formation.',
  },
  {
    icon: (
      <svg width="16" height="16" viewBox="0 0 20 20" fill="none">
        <path d="M4 10a6 6 0 1112 0" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
        <circle cx="10" cy="10" r="2" fill="currentColor" />
      </svg>
    ),
    title: 'RAG Clinical Reasoning',
    body: 'DoH clinical guidelines are vectorised and retrieved at inference time — AI recommendations are grounded in published criteria, not hallucinated.',
  },
  {
    icon: (
      <svg width="16" height="16" viewBox="0 0 20 20" fill="none">
        <path d="M3 15l4-8 3 5 3-3 4 6" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    ),
    title: 'SLA Queue Management',
    body: 'Cases are ranked by regulatory SLA deadline. Complaints surface with amber highlighting so reviewers never miss a statutory priority.',
  },
  {
    icon: (
      <svg width="16" height="16" viewBox="0 0 20 20" fill="none">
        <rect x="3" y="3" width="14" height="14" rx="3" stroke="currentColor" strokeWidth="1.8" />
        <path d="M7 10l2.5 2.5L13 8" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    ),
    title: 'CBUAE 2025 Compliant',
    body: 'Append-only audit tables, data residency in UAE Azure regions, and denial codes constrained to the official Shafafiya taxonomy.',
  },
  {
    icon: (
      <svg width="16" height="16" viewBox="0 0 20 20" fill="none">
        <path d="M10 2l2 6h6l-5 3.6L15 18l-5-3.6L5 18l2-6.4L2 8h6z" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" />
      </svg>
    ),
    title: 'Reviewer Decision Support',
    body: "AI briefings present criterion-by-criterion evidence with strength indicators. Reviewers override with a categorised reason — every divergence is logged.",
  },
]

export default function FeaturesSection() {
  const ref = useRef(null)
  const inView = useInView(ref, { once: true, margin: '-80px' })

  return (
    <section
      id="features"
      ref={ref}
      className="py-28 relative overflow-hidden"
      style={{
        background: 'linear-gradient(150deg, #D6EFEA 0%, #EAF7F4 25%, #F5FBF9 55%, #E8F5F2 100%)',
      }}
    >
      {/* Radial depth glows */}
      <div
        className="absolute top-0 right-0 w-[700px] h-[700px] rounded-full pointer-events-none"
        style={{
          background: 'radial-gradient(circle, rgba(45,123,110,0.12) 0%, transparent 65%)',
        }}
      />
      <div
        className="absolute bottom-0 left-0 w-[500px] h-[500px] rounded-full pointer-events-none"
        style={{
          background: 'radial-gradient(circle, rgba(45,123,110,0.1) 0%, transparent 65%)',
        }}
      />
      <div
        className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[400px] h-[400px] rounded-full pointer-events-none"
        style={{
          background: 'radial-gradient(circle, rgba(45,123,110,0.06) 0%, transparent 70%)',
        }}
      />

      <div className="relative max-w-7xl mx-auto px-6 lg:px-8">

        {/* Section header */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={inView ? { opacity: 1, y: 0 } : {}}
          transition={{ duration: 0.5 }}
          className="mb-16"
        >
          <HyperText
            as="p"
            startOnView
            animateOnHover
            delay={100}
            duration={600}
            className="text-primary text-xs font-semibold uppercase tracking-widest mb-4 overflow-visible py-0 leading-normal"
          >
            Capabilities
          </HyperText>
          <div className="flex flex-col lg:flex-row lg:items-end justify-between gap-6">
            <h2 className="font-display text-4xl lg:text-5xl font-extralight text-heading leading-tight max-w-lg" style={{ letterSpacing: '-0.02em' }}>
              One platform.<br />End-to-end prior auth.
            </h2>
            <p className="text-body lg:text-right max-w-sm text-sm leading-relaxed">
              From Shafafiya intake to authorisation number — AI-assisted,
              Shafafiya-compliant, and audit-ready for CBUAE inspection.
            </p>
          </div>
        </motion.div>

        {/* Split layout */}
        <div className="grid lg:grid-cols-2 gap-10 lg:gap-14 items-center">

          {/* Left — glass pipeline visual */}
          <motion.div
            initial={{ opacity: 0, x: -20 }}
            animate={inView ? { opacity: 1, x: 0 } : {}}
            transition={{ delay: 0.1, duration: 0.6 }}
            className="flex justify-center"
          >
            <div
              className="relative w-full max-w-[500px] rounded-3xl p-8"
              style={{
                background: 'linear-gradient(145deg, rgba(45,123,110,0.18) 0%, rgba(232,245,242,0.75) 40%, rgba(45,123,110,0.1) 100%)',
                border: '1px solid rgba(45,123,110,0.25)',
                boxShadow: '0 8px 40px rgba(45,123,110,0.14), 0 2px 8px rgba(45,123,110,0.08), inset 0 1px 0 rgba(255,255,255,0.7)',
                backdropFilter: 'blur(16px)',
              }}
            >
              {/* Top shimmer line */}
              <div
                className="absolute top-0 left-8 right-8 h-px rounded-full"
                style={{
                  background: 'linear-gradient(90deg, transparent, rgba(45,123,110,0.5), transparent)',
                }}
              />

              {/* Header row */}
              <div className="flex items-center justify-between mb-5">
                <span className="text-primary/60 text-xs font-medium uppercase tracking-widest">
                  Pipeline Architecture
                </span>
                <span className="flex items-center gap-1.5 text-xs font-medium" style={{ color: '#2D7B6E' }}>
                  <span
                    className="w-1.5 h-1.5 rounded-full animate-pulse"
                    style={{ backgroundColor: '#2D7B6E' }}
                  />
                  Active
                </span>
              </div>

              {/* The DatabaseWithRestApi component */}
              <DatabaseWithRestApi
                badgeTexts={{
                  first: 'Shafafiya',
                  second: 'Eligibility',
                  third: 'AI Review',
                  fourth: 'Authorise',
                }}
                buttonTexts={{
                  first: 'Clinical Criteria',
                  second: 'Policy Rules',
                }}
                title="Multi-agent prior auth pipeline"
                circleText="AI"
                lightColor="#2D7B6E"
                className="w-full max-w-none"
              />

              {/* Stats strip */}
              <div
                className="mt-5 pt-4 grid grid-cols-3 gap-4"
                style={{ borderTop: '1px solid rgba(45,123,110,0.2)' }}
              >
                {[
                  { label: 'Agents',   num: 6,    decimals: 0, suffix: '',  delay: 0.3 },
                  { label: 'Avg. Time',num: 8.3,  decimals: 1, suffix: 's', delay: 0.5 },
                  { label: 'Accuracy', num: 99.1, decimals: 1, suffix: '%', delay: 0.7 },
                ].map((s) => (
                  <div key={s.label} className="text-center">
                    <p className="font-semibold text-xl tabular-nums" style={{ color: '#1A3D37' }}>
                      <NumberTicker
                        value={s.num}
                        decimalPlaces={s.decimals}
                        delay={s.delay}
                        className="font-semibold text-xl tracking-normal"
                        style={{ color: '#1A3D37' }}
                      />
                      {s.suffix}
                    </p>
                    <p className="text-xs mt-0.5" style={{ color: 'rgba(45,123,110,0.7)' }}>{s.label}</p>
                  </div>
                ))}
              </div>
            </div>
          </motion.div>

          {/* Right — feature cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {FEATURES.map((feature, i) => (
              <motion.div
                key={feature.title}
                initial={{ opacity: 0, y: 10 }}
                animate={inView ? { opacity: 1, y: 0 } : {}}
                transition={{ delay: 0.18 + i * 0.07, duration: 0.4 }}
                className="group relative rounded-2xl p-5 cursor-default transition-all duration-300 min-w-0 overflow-hidden"
                style={{
                  background: 'linear-gradient(145deg, rgba(255,255,255,0.85) 0%, rgba(210,240,235,0.5) 100%)',
                  border: '1px solid rgba(45,123,110,0.15)',
                  boxShadow: '0 2px 8px rgba(45,123,110,0.06)',
                }}
                onMouseEnter={(e) => {
                  e.currentTarget.style.background = 'linear-gradient(145deg, rgba(232,245,242,0.95) 0%, rgba(200,235,229,0.7) 100%)'
                  e.currentTarget.style.boxShadow = '0 6px 20px rgba(45,123,110,0.14), 0 1px 4px rgba(45,123,110,0.08)'
                  e.currentTarget.style.transform = 'translateY(-2px)'
                  e.currentTarget.style.borderColor = 'rgba(45,123,110,0.28)'
                }}
                onMouseLeave={(e) => {
                  e.currentTarget.style.background = 'linear-gradient(145deg, rgba(255,255,255,0.85) 0%, rgba(210,240,235,0.5) 100%)'
                  e.currentTarget.style.boxShadow = '0 2px 8px rgba(45,123,110,0.06)'
                  e.currentTarget.style.transform = 'translateY(0)'
                  e.currentTarget.style.borderColor = 'rgba(45,123,110,0.15)'
                }}
              >
                {/* Top shimmer on hover */}
                <div
                  className="absolute top-0 left-4 right-4 h-px rounded-full opacity-0 group-hover:opacity-100 transition-opacity"
                  style={{
                    background: 'linear-gradient(90deg, transparent, rgba(45,123,110,0.25), transparent)',
                  }}
                />

                <div
                  className="w-8 h-8 rounded-xl flex items-center justify-center mb-3 transition-all duration-300"
                  style={{
                    background: 'rgba(45,123,110,0.08)',
                    color: '#2D7B6E',
                  }}
                >
                  {feature.icon}
                </div>
                <HyperText
                  as="h3"
                  startOnView={false}
                  animateOnHover
                  duration={500}
                  className="font-semibold text-heading text-sm mb-1.5 leading-snug overflow-hidden py-0 w-full"
                >
                  {feature.title}
                </HyperText>
                <p className="text-body text-xs leading-relaxed break-words">
                  {feature.body}
                </p>
              </motion.div>
            ))}
          </div>

        </div>
      </div>
    </section>
  )
}
