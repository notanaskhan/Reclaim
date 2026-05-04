'use client'

import { useState } from 'react'
import { useRouter } from 'next/navigation'
import { ShieldCheck, Eye, EyeOff } from 'lucide-react'
import { authApi } from '@/lib/api'
import { persistSession } from '@/lib/auth'

export default function LoginPage() {
  const router = useRouter()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPass, setShowPass] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setError(null)
    setLoading(true)
    try {
      const session = await authApi.login(email, password)
      persistSession(session)
      router.push('/queue')
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : 'Invalid credentials'
      setError(message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-[#0F1C1A] flex items-center justify-center px-4">
      <div className="w-full max-w-sm">
        {/* Brand */}
        <div className="flex items-center gap-2.5 mb-8 justify-center">
          <div className="w-8 h-8 rounded-xl bg-[#7BC4B8]/15 border border-[#7BC4B8]/25 flex items-center justify-center">
            <ShieldCheck size={15} className="text-[#7BC4B8]" />
          </div>
          <span
            className="font-display font-extralight text-2xl text-white/90"
            style={{ letterSpacing: '-0.02em' }}
          >
            ReClaim
          </span>
        </div>

        {/* Card */}
        <div className="rounded-2xl border border-white/[0.07] bg-white/[0.04] backdrop-blur-sm px-7 py-8">
          <h1
            className="font-display font-extralight text-2xl text-white mb-1"
            style={{ letterSpacing: '-0.02em' }}
          >
            Sign in
          </h1>
          <p className="text-white/35 text-sm mb-7">Prior Auth Reviewer Portal</p>

          <form onSubmit={handleSubmit} className="space-y-4">
            {/* Email */}
            <div>
              <label className="text-[10px] font-medium text-white/25 uppercase tracking-[0.1em] block mb-1.5">
                Email
              </label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                autoComplete="email"
                placeholder="reviewer@reclaim.ae"
                className="w-full bg-white/[0.04] border border-white/[0.08] rounded-lg px-4 py-2.5 text-sm text-white/80 placeholder:text-white/20 focus:outline-none focus:border-[#7BC4B8]/40 transition-colors"
              />
            </div>

            {/* Password */}
            <div>
              <label className="text-[10px] font-medium text-white/25 uppercase tracking-[0.1em] block mb-1.5">
                Password
              </label>
              <div className="relative">
                <input
                  type={showPass ? 'text' : 'password'}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  autoComplete="current-password"
                  placeholder="••••••••"
                  className="w-full bg-white/[0.04] border border-white/[0.08] rounded-lg px-4 py-2.5 pr-10 text-sm text-white/80 placeholder:text-white/20 focus:outline-none focus:border-[#7BC4B8]/40 transition-colors"
                />
                <button
                  type="button"
                  onClick={() => setShowPass((v) => !v)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-white/25 hover:text-white/50 transition-colors"
                >
                  {showPass ? <EyeOff size={14} /> : <Eye size={14} />}
                </button>
              </div>
            </div>

            {/* Error */}
            {error && (
              <p className="text-xs text-red-400 bg-red-500/10 border border-red-500/20 rounded-lg px-3 py-2">
                {error}
              </p>
            )}

            {/* Submit */}
            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 rounded-lg bg-[#7BC4B8]/20 text-[#7BC4B8] border border-[#7BC4B8]/30 text-sm font-medium hover:bg-[#7BC4B8]/30 disabled:opacity-50 transition-all mt-1"
            >
              {loading ? 'Signing in…' : 'Sign in'}
            </button>
          </form>
        </div>

        <p className="text-center text-xs text-white/20 mt-6">
          ReClaim · AuthIQ · UAE Prior Authorisation
        </p>
      </div>
    </div>
  )
}
