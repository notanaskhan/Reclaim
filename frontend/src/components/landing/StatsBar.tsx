'use client'

import { motion } from 'framer-motion'
import { useInView } from 'framer-motion'
import { useRef } from 'react'

const STATS = [
  {
    value: '6',
    unit: 'AI Agents',
    description: 'Intake → Validate → Comply → RAG → COB → Adjudicate',
  },
  {
    value: '< 10s',
    unit: 'Processing Time',
    description: 'Average end-to-end from raw EDI to adjudicated FHIR claim',
  },
  {
    value: '$500K',
    unit: 'Aggregate Exposure',
    description: 'Stop-loss threshold monitored per employer plan in real time',
  },
]

export default function StatsBar() {
  const ref = useRef(null)
  const inView = useInView(ref, { once: true, margin: '-80px' })

  return (
    <section ref={ref} id="stats" className="bg-white border-b border-border">
      <div className="max-w-7xl mx-auto px-6 lg:px-8">
        <div className="grid md:grid-cols-3 divide-y md:divide-y-0 md:divide-x divide-border">
          {STATS.map((stat, i) => (
            <motion.div
              key={stat.unit}
              initial={{ opacity: 0, y: 16 }}
              animate={inView ? { opacity: 1, y: 0 } : {}}
              transition={{ delay: i * 0.1, duration: 0.5, ease: "easeOut" }}
              className="px-8 py-10 flex flex-col gap-1.5"
            >
              <div className="flex items-baseline gap-2">
                <span className="font-serif text-4xl font-semibold text-heading">
                  {stat.value}
                </span>
                <span className="text-primary font-semibold text-sm uppercase tracking-wide">
                  {stat.unit}
                </span>
              </div>
              <p className="text-body text-sm leading-relaxed">{stat.description}</p>
            </motion.div>
          ))}
        </div>
      </div>
    </section>
  )
}
