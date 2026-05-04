'use client'

import { useRef } from 'react'
import { motion, useInView } from 'framer-motion'

const PAIN_POINTS = [
  {
    number: '01',
    title: 'Manual review bottlenecks',
    body: 'Claims processors spend hours validating NPI numbers, checking eligibility, and applying NCCI edits — work that should take milliseconds.',
  },
  {
    number: '02',
    title: 'Stop-loss surprises',
    body: "Individual and aggregate thresholds breach before anyone notices. By the time finance flags it, the employer's liability has already grown.",
  },
  {
    number: '03',
    title: 'No defensible audit trail',
    body: "When a claim is disputed, there's no tamper-proof record of every adjudication decision, rule applied, or coverage determination made.",
  },
]

export default function ProblemSection() {
  const ref = useRef(null)
  const inView = useInView(ref, { once: true, margin: '-100px' })

  return (
    <section id="problem" ref={ref} className="py-28 bg-background">
      <div className="max-w-7xl mx-auto px-6 lg:px-8 grid lg:grid-cols-2 gap-16 lg:gap-24 items-start">
        {/* Left — Headline */}
        <motion.div
          initial={{ opacity: 0, x: -24 }}
          animate={inView ? { opacity: 1, x: 0 } : {}}
          transition={{ duration: 0.6, ease: "easeOut" }}
          className="lg:sticky lg:top-28"
        >
          <p className="text-primary text-xs font-semibold uppercase tracking-widest mb-4">
            The Problem
          </p>
          <h2 className="font-serif text-4xl lg:text-5xl font-semibold leading-[1.1] text-heading">
            Claims leakage costs self-funded employers{' '}
            <span className="text-primary">billions</span> every year.
          </h2>
          <p className="text-body text-lg leading-relaxed mt-6 max-w-md">
            Legacy claims administration relies on manual review, static rule tables, and disconnected
            systems — creating compounding inefficiencies at every step.
          </p>
          <div className="mt-8 flex items-center gap-3">
            <div className="h-px w-12 bg-primary/40" />
            <p className="text-muted text-sm">Sound familiar?</p>
          </div>
        </motion.div>

        {/* Right — Pain points */}
        <div className="flex flex-col gap-0">
          {PAIN_POINTS.map((point, i) => (
            <motion.div
              key={point.number}
              initial={{ opacity: 0, y: 20 }}
              animate={inView ? { opacity: 1, y: 0 } : {}}
              transition={{ delay: 0.1 + i * 0.12, duration: 0.55, ease: "easeOut" }}
              className="flex gap-6 py-8 border-b border-border last:border-0 group"
            >
              <span className="text-primary/30 font-serif text-4xl font-semibold leading-none shrink-0 group-hover:text-primary transition-colors">
                {point.number}
              </span>
              <div>
                <h3 className="text-heading font-semibold text-lg mb-2">{point.title}</h3>
                <p className="text-body leading-relaxed">{point.body}</p>
              </div>
            </motion.div>
          ))}
        </div>
      </div>
    </section>
  )
}
