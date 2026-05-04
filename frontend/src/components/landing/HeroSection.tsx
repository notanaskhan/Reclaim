'use client'

import Link from 'next/link'
import { motion } from 'framer-motion'
import { Waves } from '@/components/ui/wave-background'
import { HyperText } from '@/components/ui/hyper-text'
import DisplayCards from '@/components/ui/display-cards'

const fadeUp = {
  hidden: { opacity: 0, y: 24 },
  visible: (i: number) => ({
    opacity: 1,
    y: 0,
    transition: { delay: i * 0.12, duration: 0.6, type: 'tween' as const },
  }),
}

// Subtle neutral shadow overlays — depth through darkness not teal tinting
const BACK_OVERLAY = `before:absolute before:w-full before:h-full before:content-[''] before:bg-black/[0.28] before:left-0 before:top-0 before:transition-opacity before:duration-700 hover:before:opacity-0`
const MID_OVERLAY  = `before:absolute before:w-full before:h-full before:content-[''] before:bg-black/[0.14] before:left-0 before:top-0 before:transition-opacity before:duration-700 hover:before:opacity-0`
const CARD_BASE    = 'bg-white/[0.08] border-white/[0.14] backdrop-blur-md hover:bg-white/[0.12] hover:border-white/25'

const CLAIM_CARDS = [
  {
    title: 'PA-20241103-0042',
    patientName: 'Ahmed Al Mansoori',
    memberId: 'MBR-081042',
    provider: 'Cleveland Clinic Abu Dhabi',
    diagnosisCode: 'ICD-10: M16.11  ·  CPT: 27447',
    description: 'Total Hip Replacement  ·  AED 85,000',
    planGroup: 'Daman · Enhanced Network',
    date: 'Submitted 3 Nov 2024',
    statusLabel: 'Approved',
    statusClassName: 'bg-emerald-500/15 text-emerald-400 border-emerald-500/25',
    titleClassName: 'text-white/70',
    compact: true,
    className: `[grid-area:stack] hover:-translate-y-20 ${BACK_OVERLAY} grayscale-[55%] hover:grayscale-0 ${CARD_BASE}`,
  },
  {
    title: 'PA-20241103-0061',
    patientName: 'Fatima Al Rashidi',
    memberId: 'MBR-093261',
    provider: 'Mediclinic City Hospital',
    diagnosisCode: 'ICD-10: Z51.1  ·  CPT: 96413',
    description: 'Chemotherapy Session  ·  AED 42,300',
    planGroup: 'MetLife · VIP Plan',
    date: 'Submitted 3 Nov 2024',
    statusLabel: 'Pending Info',
    statusClassName: 'bg-amber-500/15 text-amber-400 border-amber-500/25',
    titleClassName: 'text-white/80',
    compact: true,
    className: `[grid-area:stack] -translate-x-16 translate-y-10 hover:-translate-y-8 ${MID_OVERLAY} grayscale-[30%] hover:grayscale-0 ${CARD_BASE}`,
  },
  {
    title: 'PA-20241103-0078',
    patientName: 'Khalid Al Zaabi',
    memberId: 'MBR-074178',
    provider: 'Sheikh Khalifa Medical City',
    diagnosisCode: 'ICD-10: I21.09  ·  CPT: 92928',
    description: 'Cardiac Stent Procedure  ·  AED 124,000',
    planGroup: 'AXA · Premium Plan',
    date: 'Submitted 3 Nov 2024',
    statusLabel: 'AI Review',
    statusClassName: 'bg-[#2D7B6E]/30 text-[#7BC4B8] border-[#7BC4B8]/30',
    networkStatus: 'In-Network',
    oopImpact: 'JAWDA Certified',
    titleClassName: 'text-[#7BC4B8]',
    className: `[grid-area:stack] -translate-x-32 translate-y-20 hover:translate-y-10 ${CARD_BASE}`,
  },
]

export default function HeroSection() {
  return (
    <section
      id="hero"
      className="relative min-h-screen flex items-center overflow-hidden bg-[#1A3D37]"
    >
      <Waves
        className="absolute inset-0 w-full h-full"
        strokeColor="rgba(255,255,255,0.08)"
        backgroundColor="transparent"
        pointerSize={0.8}
      />

      <div className="absolute top-0 right-0 w-[60vw] h-[60vw] max-w-3xl max-h-3xl rounded-full bg-primary/20 blur-3xl pointer-events-none" />
      <div className="absolute bottom-0 left-0 w-[40vw] h-[40vw] max-w-xl max-h-xl rounded-full bg-primary/10 blur-3xl pointer-events-none" />

      <div className="relative z-10 max-w-7xl mx-auto px-6 lg:px-8 pt-32 pb-24 grid lg:grid-cols-2 gap-16 items-stretch min-h-[calc(100vh-7rem)] w-full">

        {/* Left — Copy */}
        <div className="flex flex-col justify-center gap-6">
          <motion.div
            custom={0}
            initial="hidden"
            animate="visible"
            variants={fadeUp}
            className="font-display text-4xl lg:text-5xl xl:text-6xl font-extralight leading-[1.08] text-white"
            style={{ letterSpacing: '-0.02em' }}
          >
            <HyperText
              as="span"
              startOnView
              animateOnHover
              delay={200}
              duration={650}
              className="block font-display font-extralight leading-[1.08] text-white overflow-visible py-0 text-4xl lg:text-5xl xl:text-6xl"
              style={{ letterSpacing: '-0.02em' }}
            >
              AI-Powered Prior Auth
            </HyperText>
            <HyperText
              as="span"
              startOnView
              animateOnHover
              delay={350}
              duration={650}
              className="block font-display font-extralight leading-[1.08] text-white overflow-visible py-0 text-4xl lg:text-5xl xl:text-6xl"
              style={{ letterSpacing: '-0.02em' }}
            >
              for UAE Health
            </HyperText>
            <HyperText
              as="span"
              startOnView
              animateOnHover
              delay={500}
              duration={650}
              className="block font-display font-extralight leading-[1.08] overflow-visible py-0 text-4xl lg:text-5xl xl:text-6xl"
              style={{ letterSpacing: '-0.02em', color: '#7BC4B8' }}
            >
              Insurance.
            </HyperText>
          </motion.div>

          <motion.p
            custom={1}
            initial="hidden"
            animate="visible"
            variants={fadeUp}
            className="text-white/60 text-lg leading-relaxed max-w-lg"
          >
            Decision support for medical reviewers. Shafafiya-compliant, CBUAE 2025 aligned, and built for UAE TPAs and insurers.
          </motion.p>

          <motion.div
            custom={2}
            initial="hidden"
            animate="visible"
            variants={fadeUp}
            className="flex flex-wrap items-center gap-4 pt-2"
          >
            <Link
              href="/login"
              className="inline-flex items-center gap-2.5 px-6 py-3 rounded-full bg-primary text-white font-medium text-sm hover:bg-primary-hover transition-colors shadow-lg shadow-primary/30"
            >
              Sign In
              <svg width="14" height="14" viewBox="0 0 14 14" fill="none">
                <path d="M2 7h10M7 2l5 5-5 5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </Link>
            <a
              href="#features"
              className="inline-flex items-center gap-2 text-white/60 hover:text-white text-sm font-medium transition-colors"
            >
              See how it works
              <svg width="14" height="14" viewBox="0 0 14 14" fill="none">
                <path d="M7 2v10M2 7l5 5 5-5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </a>
          </motion.div>
        </div>

        {/* Right — Stacked claim cards */}
        {/* opacity-0 class ensures server-rendered HTML starts invisible (prevents FOUC flash before Framer Motion hydrates) */}
        <motion.div
          initial={{ opacity: 0, x: 40 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ delay: 0.4, duration: 0.8, ease: 'easeOut' }}
          className="hidden lg:flex items-center justify-center self-stretch opacity-0"
        >
          {/* translate-x-16 counters the leftward stack offset; -translate-y-20 lifts the group higher */}
          <div className="overflow-visible translate-x-16 -translate-y-20">
            <DisplayCards cards={CLAIM_CARDS} />
          </div>
        </motion.div>
      </div>

      {/* Scroll hint */}
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ delay: 1.2 }}
        className="absolute bottom-8 left-1/2 -translate-x-1/2 flex flex-col items-center gap-2"
      >
        <p className="text-white/30 text-xs tracking-widest uppercase">Scroll</p>
        <div className="w-px h-8 bg-gradient-to-b from-white/30 to-transparent" />
      </motion.div>
    </section>
  )
}
