'use client'

import { useRef, useState, useEffect } from 'react'
import { motion, useInView } from 'framer-motion'
import {
  AnimatedCard,
  CardBody,
  CardTitle,
  CardDescription,
  CardVisual,
  Visual3,
} from '@/components/ui/animated-card-chart'

const BULLETS = [
  'Per-member year-to-date tracking against individually configured ISL thresholds',
  'Early-warning flags fire at 80% of threshold — well before a breach reaches finance',
  'Aggregate stop-loss exposure tracked in real time against the employer-level limit',
]

const STATS = [
  { value: '$50K', label: 'Avg. ISL Threshold' },
  { value: '1,200+', label: 'Members Tracked' },
  { value: '< 2 s', label: 'Decision Latency' },
]

const MINI_METRICS = [
  { label: 'Members Near Threshold', value: '3', color: '#7BC4B8' },
  { label: 'ISL Limit (Per Member)', value: '$50K', color: 'rgba(255,255,255,0.65)' },
  { label: 'Aggregate Consumed', value: '$936K', color: '#7BC4B8' },
  { label: 'Employer Limit', value: '$1.2M', color: 'rgba(255,255,255,0.65)' },
]

export default function StopLossCallout() {
  const ref = useRef(null)
  const inView = useInView(ref, { once: false, margin: '-80px' })

  // Each time the section enters view: wait 400 ms (section fade-in finishes),
  // then pulse the chart active for 2500 ms, then reset so hover still works.
  const [chartActive, setChartActive] = useState(false)
  useEffect(() => {
    if (inView) {
      const entry = setTimeout(() => {
        setChartActive(true)
        const reset = setTimeout(() => setChartActive(false), 2500)
        return () => clearTimeout(reset)
      }, 400)
      return () => clearTimeout(entry)
    } else {
      setChartActive(false)
    }
  }, [inView])

  return (
    <section
      id="stop-loss"
      ref={ref}
      className="relative min-h-screen flex items-center overflow-hidden bg-[#1A3D37]"
    >

      <div className="relative z-10 w-full max-w-7xl mx-auto px-6 lg:px-8 py-24 grid lg:grid-cols-2 gap-16 items-center">

        {/* ── Left: copy ── */}
        <motion.div
          initial={{ opacity: 0, x: -24 }}
          animate={inView ? { opacity: 1, x: 0 } : { opacity: 0, x: -24 }}
          transition={{ duration: 0.6, ease: 'easeOut' }}
          className="flex flex-col"
        >
          <p className="text-[#7BC4B8] text-xs font-medium uppercase tracking-[0.2em] mb-5">
            Stop-Loss Intelligence
          </p>

          <h2
            className="font-display font-extralight text-4xl lg:text-5xl text-white leading-[1.1]"
            style={{ letterSpacing: '-0.02em' }}
          >
            Know before
            <br />
            <span style={{ color: '#7BC4B8' }}>you breach.</span>
          </h2>

          <p className="text-white/55 text-lg leading-relaxed mt-5 max-w-md">
            Reclaim tracks every member&apos;s year-to-date exposure against their
            stop-loss threshold in real time. Finance gets visibility — not surprises.
          </p>

          {/* Stats row */}
          <div className="grid grid-cols-3 gap-6 mt-8 pb-8 border-b border-white/[0.1]">
            {STATS.map((s) => (
              <div key={s.label}>
                <p
                  className="font-display font-extralight text-2xl text-white"
                  style={{ letterSpacing: '-0.02em' }}
                >
                  {s.value}
                </p>
                <p className="text-white/40 text-xs mt-1 leading-snug">{s.label}</p>
              </div>
            ))}
          </div>

          {/* Bullets */}
          <ul className="mt-8 space-y-3.5">
            {BULLETS.map((item) => (
              <li
                key={item}
                className="flex items-start gap-3 text-white/60 text-sm leading-relaxed"
              >
                <span className="mt-0.5 w-4 h-4 rounded-full bg-[#7BC4B8]/10 border border-[#7BC4B8]/30 flex items-center justify-center shrink-0">
                  <svg width="8" height="8" viewBox="0 0 8 8" fill="none">
                    <path
                      d="M1.5 4l2 2 3-3"
                      stroke="#7BC4B8"
                      strokeWidth="1.5"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  </svg>
                </span>
                {item}
              </li>
            ))}
          </ul>
        </motion.div>

        {/* ── Right: single animated card ── */}
        <motion.div
          initial={{ opacity: 0, y: 28 }}
          animate={inView ? { opacity: 1, y: 0 } : { opacity: 0, y: 28 }}
          transition={{ delay: 0.2, duration: 0.65, ease: 'easeOut' }}
        >
          <AnimatedCard className="border-white/[0.1] bg-white/[0.05] shadow-none backdrop-blur-sm">

            {/* Taller visual — teal primary, amber for warning bars */}
            <CardVisual className="h-[220px]">
              <Visual3
                mainColor="#7BC4B8"
                secondaryColor="#4A9B8F"
                gridColor="rgba(123,196,184,0.07)"
                active={chartActive}
              />
            </CardVisual>

            <CardBody className="border-white/[0.08] gap-4" style={{ background: 'transparent' }}>

              {/* Header row */}
              <div className="flex items-center justify-between w-full">
                <CardTitle className="text-white/90 text-sm font-medium">
                  Stop-Loss Dashboard
                </CardTitle>
                <span className="flex items-center gap-1.5 text-[10px] text-[#7BC4B8] font-medium">
                  <span className="w-1.5 h-1.5 rounded-full bg-[#7BC4B8] animate-pulse" />
                  Live
                </span>
              </div>

              <CardDescription className="text-white/45 text-xs leading-relaxed">
                Real-time individual and aggregate stop-loss exposure — updated on every adjudication decision.
              </CardDescription>

              {/* Mini metrics grid */}
              <div className="grid grid-cols-2 gap-3 pt-1">
                {MINI_METRICS.map((m) => (
                  <div
                    key={m.label}
                    className="rounded-lg border border-white/[0.07] bg-white/[0.04] px-3 py-2.5"
                  >
                    <p
                      className="text-base font-semibold"
                      style={{ color: m.color }}
                    >
                      {m.value}
                    </p>
                    <p className="text-[11px] text-white/35 mt-0.5 leading-snug">{m.label}</p>
                  </div>
                ))}
              </div>

              {/* Progress bar — aggregate consumption */}
              <div className="pt-1">
                <div className="flex items-center justify-between mb-1.5">
                  <p className="text-[11px] text-white/40">Aggregate Limit Consumed</p>
                  <p className="text-[11px] text-[#7BC4B8] font-medium">78%</p>
                </div>
                <div className="w-full h-1.5 rounded-full bg-white/[0.08]">
                  <motion.div
                    initial={{ width: 0 }}
                    animate={inView ? { width: '78%' } : { width: 0 }}
                    transition={{ delay: 0.6, duration: 1.2, ease: 'easeOut' }}
                    className="h-full rounded-full bg-gradient-to-r from-[#2D7B6E] to-[#7BC4B8]"
                  />
                </div>
              </div>

            </CardBody>
          </AnimatedCard>
        </motion.div>

      </div>
    </section>
  )
}
