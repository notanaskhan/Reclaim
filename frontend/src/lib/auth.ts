/**
 * Lightweight client-side auth state. The backend issues JWTs containing
 * (user_id, tenant_id, role); the login response also exposes name + role for
 * display. We persist the full session object in localStorage so the app
 * shell, audit log, and request submitters can read consistent metadata.
 */

import type { AuthSession } from './api'

export interface PersistedAuthUser {
  user_id: string
  tenant_id: string
  name: string
  role: string
}

const TOKEN_KEY = 'access_token'
const USER_KEY = 'auth_user'

export function persistSession(session: AuthSession): void {
  if (typeof window === 'undefined') return
  const user: PersistedAuthUser = {
    user_id: session.user_id,
    tenant_id: session.tenant_id,
    name: session.name,
    role: session.role,
  }
  localStorage.setItem(TOKEN_KEY, session.access_token)
  localStorage.setItem(USER_KEY, JSON.stringify(user))
}

export function getStoredUser(): PersistedAuthUser | null {
  if (typeof window === 'undefined') return null
  const raw = localStorage.getItem(USER_KEY)
  if (!raw) return null
  try {
    return JSON.parse(raw) as PersistedAuthUser
  } catch {
    return null
  }
}

export function getStoredToken(): string | null {
  if (typeof window === 'undefined') return null
  return localStorage.getItem(TOKEN_KEY)
}

export function clearSession(): void {
  if (typeof window === 'undefined') return
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(USER_KEY)
}
