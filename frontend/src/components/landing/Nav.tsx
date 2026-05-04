'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { cn } from '@/lib/utils'

export default function Nav() {
  const [scrolled, setScrolled] = useState(false)

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 20)
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  return (
    <nav
      className={cn(
        'fixed top-0 left-0 right-0 z-50 transition-all duration-500',
        scrolled
          ? 'bg-white/[0.06] backdrop-blur-xl border-b border-white/[0.08]'
          : 'bg-transparent'
      )}
    >
      <div className="max-w-7xl mx-auto px-6 lg:px-8 h-16 flex items-center justify-between">

        {/* Wordmark */}
        <Link href="/">
          <span
            className="font-display font-extralight text-xl text-white tracking-tight"
            style={{ letterSpacing: '-0.02em' }}
          >
            Reclaim
          </span>
        </Link>

        {/* CTA */}
        <Link
          href="/login"
          className="inline-flex items-center gap-2 px-5 py-2 rounded-full text-sm font-medium border border-white/[0.18] text-white/80 hover:bg-white/[0.08] hover:text-white backdrop-blur-sm transition-all duration-300"
        >
          Sign In
          <svg width="12" height="12" viewBox="0 0 12 12" fill="none">
            <path d="M2 6h8M6 2l4 4-4 4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </Link>

      </div>
    </nav>
  )
}
