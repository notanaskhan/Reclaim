import { cn } from '@/lib/utils'

export function SectionLabel({
  children,
  className,
}: {
  children: React.ReactNode
  className?: string
}) {
  return (
    <p
      className={cn(
        'text-xs font-medium tracking-widest uppercase text-primary',
        className,
      )}
    >
      {children}
    </p>
  )
}
