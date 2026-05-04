'use client'

export default function Footer() {
  return (
    <footer className="bg-[#111F1D] border-t border-white/[0.06]">
      <div className="max-w-7xl mx-auto px-6 lg:px-8 py-6 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <span className="w-6 h-6 rounded-md bg-[#2D7B6E] flex items-center justify-center shrink-0">
            <svg width="10" height="10" viewBox="0 0 12 12" fill="none">
              <path d="M2 3h8M2 6h5.5M2 9h4" stroke="white" strokeWidth="1.5" strokeLinecap="round" />
            </svg>
          </span>
          <span
            className="font-display font-extralight text-lg text-white/70"
            style={{ letterSpacing: '-0.02em' }}
          >
            Reclaim
          </span>
        </div>

        <p className="text-white/20 text-xs">© 2025 Reclaim</p>
      </div>
    </footer>
  )
}
