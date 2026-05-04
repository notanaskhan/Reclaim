'use client'

import { useRef } from 'react'
import { motion, useInView } from 'framer-motion'
import Link from 'next/link'
import { DottedSurface } from '@/components/ui/dotted-surface'

export default function CtaSection() {
  const ref = useRef(null)
  const inView = useInView(ref, { once: false, margin: '-80px' })

  return (
    <section
      id="cta"
      ref={ref}
      className="relative min-h-[85vh] flex items-center justify-center overflow-hidden bg-[#111F1D]"
    >
      {/* Animated dotted wave surface */}
      <DottedSurface dotColor={[123, 196, 184]} dotOpacity={0.3} />

      <div className="relative z-10 max-w-3xl mx-auto px-6 lg:px-8 text-center">
        <motion.div
          initial={{ opacity: 0, y: 28 }}
          animate={inView ? { opacity: 1, y: 0 } : { opacity: 0, y: 28 }}
          transition={{ duration: 0.7, ease: 'easeOut' }}
          className="flex flex-col items-center gap-6"
        >
          <p className="text-[#7BC4B8] text-xs font-medium uppercase tracking-[0.2em]">
            Get Started
          </p>

          <h2
            className="font-display font-extralight text-5xl lg:text-7xl text-white leading-[1.05]"
            style={{ letterSpacing: '-0.02em' }}
          >
            See it{' '}
            <span style={{ color: '#7BC4B8' }}>run.</span>
          </h2>

          <p className="text-white/50 text-lg leading-relaxed max-w-md">
            Open the reviewer queue and process a live prior-auth request —
            AI briefing, clinical criteria, and one-click decision.
          </p>

          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={inView ? { opacity: 1, y: 0 } : { opacity: 0, y: 12 }}
            transition={{ delay: 0.2, duration: 0.5, ease: 'easeOut' }}
            className="flex flex-wrap items-center justify-center gap-4 pt-2"
          >
            <Link
              href="/login"
              className="inline-flex items-center gap-2.5 px-8 py-3.5 rounded-full bg-[#2D7B6E] text-white font-medium text-sm hover:bg-[#7BC4B8] hover:text-[#0D1A18] transition-all duration-300 shadow-lg shadow-[#2D7B6E]/30"
            >
              Sign In
              <svg width="14" height="14" viewBox="0 0 14 14" fill="none">
                <path d="M2 7h10M7 2l5 5-5 5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </Link>
            <a
              href="#features"
              className="inline-flex items-center gap-2.5 px-8 py-3.5 rounded-full border border-white/[0.14] text-white/70 font-medium text-sm hover:border-[#7BC4B8]/40 hover:text-white backdrop-blur-sm transition-all duration-300"
            >
              See how it works
            </a>
          </motion.div>
        </motion.div>
      </div>
    </section>
  )
}
