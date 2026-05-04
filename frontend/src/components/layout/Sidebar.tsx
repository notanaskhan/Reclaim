'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { useQuery } from '@tanstack/react-query'
import {
  LayoutList,
  BarChart3,
  ShieldCheck,
  Settings,
  AlertCircle,
  Wifi,
  WifiOff,
  FilePlus2,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import { systemApi } from '@/lib/api'

const NAV_ITEMS = [
  { href: '/queue',     label: 'Prior Auth Queue', icon: LayoutList },
  { href: '/submit',    label: 'New Submission',   icon: FilePlus2  },
  { href: '/analytics', label: 'Analytics',        icon: BarChart3  },
  { href: '/admin',     label: 'Admin',            icon: Settings   },
]

export function Sidebar() {
  const pathname = usePathname()

  const { data: health, isError } = useQuery({
    queryKey: ['health'],
    queryFn: systemApi.health,
    refetchInterval: 30_000,
    retry: false,
  })

  const isHealthy = !isError && health?.status === 'healthy'
  const connectorOk = health?.shafafiya_connector === 'connected'

  return (
    <aside className="flex flex-col w-60 shrink-0 h-screen sticky top-0 bg-[#1A3D37]/20 border-r border-white/[0.06] backdrop-blur-sm">

      {/* Brand */}
      <div className="px-5 py-5 border-b border-white/[0.06]">
        <Link href="/">
          <div className="flex items-center gap-2.5">
            <div className="w-7 h-7 rounded-lg bg-[#7BC4B8]/15 border border-[#7BC4B8]/25 flex items-center justify-center">
              <ShieldCheck size={13} className="text-[#7BC4B8]" />
            </div>
            <span
              className="font-display font-extralight text-xl text-white/90 tracking-tight"
              style={{ letterSpacing: '-0.02em' }}
            >
              ReClaim
            </span>
          </div>
        </Link>
        <p className="text-[10px] text-white/25 mt-1.5 pl-9.5">AuthIQ · UAE Prior Auth</p>
      </div>

      {/* Navigation */}
      <nav className="flex-1 px-3 py-4 space-y-0.5 overflow-y-auto">
        {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
          const active = pathname === href || pathname.startsWith(href + '/')
          return (
            <Link
              key={href}
              href={href}
              className={cn(
                'flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition-all duration-200',
                active
                  ? 'bg-white/[0.08] text-[#7BC4B8]'
                  : 'text-white/45 hover:bg-white/[0.05] hover:text-white/80',
              )}
            >
              <Icon
                size={15}
                className={cn('shrink-0', active ? 'text-[#7BC4B8]' : 'text-white/35')}
              />
              {label}
            </Link>
          )
        })}
      </nav>

      {/* Status footer */}
      <div className="px-5 py-4 border-t border-white/[0.06] space-y-2">
        {/* API health */}
        <div className="flex items-center gap-2">
          {isHealthy ? (
            <>
              <span className="relative flex h-1.5 w-1.5">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-[#7BC4B8] opacity-60" />
                <span className="relative inline-flex rounded-full h-1.5 w-1.5 bg-[#7BC4B8]" />
              </span>
              <span className="text-xs text-white/35">API healthy</span>
            </>
          ) : (
            <>
              <AlertCircle size={11} className="text-red-400 shrink-0" />
              <span className="text-xs text-red-400/70">API offline</span>
            </>
          )}
          {health?.version && (
            <span className="ml-auto text-[10px] text-white/20">v{health.version}</span>
          )}
        </div>

        {/* Shafafiya connector */}
        <div className="flex items-center gap-2">
          {connectorOk ? (
            <>
              <Wifi size={11} className="text-[#7BC4B8]/60 shrink-0" />
              <span className="text-xs text-white/30">Shafafiya connected</span>
            </>
          ) : (
            <>
              <WifiOff size={11} className="text-amber-400/70 shrink-0" />
              <span className="text-xs text-amber-400/60">Shafafiya offline</span>
            </>
          )}
        </div>

        {/* Queue depth */}
        {health?.queue_depth !== undefined && (
          <div className="flex items-center gap-2">
            <LayoutList size={11} className="text-white/25 shrink-0" />
            <span className="text-xs text-white/25">{health.queue_depth} in queue</span>
          </div>
        )}
      </div>
    </aside>
  )
}
