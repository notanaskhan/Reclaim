import type { Config } from 'tailwindcss'

const config: Config = {
    darkMode: ['class'],
    content: ['./src/**/*.{js,ts,jsx,tsx,mdx}'],
  theme: {
    extend: {
      colors: {
        mint: '#7BC4B8',
        background: '#F5F3EF',
        surface: '#FFFFFF',
        primary: {
          DEFAULT: '#2D7B6E',
          hover: '#245F56',
          light: '#E8F5F2',
          muted: '#ECEAF4',
        },
        border: '#E5E3DF',
        'icon-bg': '#ECEAF4',
        heading: '#1A1A1A',
        body: '#6B7280',
        muted: '#9CA3AF',
      },
      fontFamily: {
        serif: ['var(--font-playfair)', 'Georgia', 'serif'],
        sans: ['var(--font-inter)', 'system-ui', 'sans-serif'],
        display: ['var(--font-dm-sans)', 'system-ui', 'sans-serif'],
        mono: ['var(--font-jetbrains-mono)', 'ui-monospace', 'monospace'],
      },
      boxShadow: {
        card: '0 1px 4px 0 rgba(0,0,0,0.06), 0 1px 2px 0 rgba(0,0,0,0.04)',
        'card-hover': '0 4px 12px 0 rgba(0,0,0,0.08)',
      },
      borderRadius: {
        xl: '12px',
        '2xl': '16px',
      },
    },
  },
  plugins: [],
}

export default config
