'use client'

import { Component, type ReactNode } from 'react'
import { AlertCircle, RefreshCw } from 'lucide-react'

interface Props {
  children: ReactNode
  fallbackTitle?: string
  fallbackMessage?: string
}

interface State {
  hasError: boolean
  error: Error | null
}

export class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props)
    this.state = { hasError: false, error: null }
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error }
  }

  componentDidCatch(error: Error) {
    console.error('[ErrorBoundary]', error)
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex flex-col items-center justify-center py-16 px-8 text-center">
          <div className="w-12 h-12 rounded-xl bg-red-500/10 border border-red-500/20 flex items-center justify-center mb-4">
            <AlertCircle size={20} className="text-red-400" />
          </div>
          <p className="font-display font-extralight text-lg text-white/75 mb-1" style={{ letterSpacing: '-0.01em' }}>
            {this.props.fallbackTitle ?? 'Something went wrong'}
          </p>
          <p className="text-sm text-white/35 max-w-xs mb-5">
            {this.props.fallbackMessage ??
              (this.state.error?.message || 'An unexpected error occurred rendering this section.')}
          </p>
          <button onClick={() => this.setState({ hasError: false, error: null })}
            className="inline-flex items-center gap-1.5 px-4 py-2 border border-white/[0.1] rounded-lg text-sm text-white/50 hover:bg-white/[0.05] hover:text-white/70 transition-all">
            <RefreshCw size={13} />
            Try again
          </button>
        </div>
      )
    }

    return this.props.children
  }
}
