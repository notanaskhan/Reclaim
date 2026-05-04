import { z } from 'zod'
import { auditTrailResponseSchema, priorAuthDetailResponseSchema } from './schemas/apiResponses'
import type { AuditTrail, PriorAuthDetail } from './types'

export function isApiStrictMode(): boolean {
  return process.env.NEXT_PUBLIC_API_STRICT === 'true'
}

function logZodFailure(label: string, error: z.ZodError, raw: unknown): void {
  if (typeof window !== 'undefined' && isApiStrictMode()) {
    console.error(`[API strict] ${label}`, error.flatten(), raw)
  } else if (typeof window !== 'undefined') {
    console.warn(`[API] ${label} response shape warning`, error.format())
  }
}

/** Validates case-detail JSON; strict mode throws on mismatch. */
export function parsePriorAuthDetailResponse(data: unknown): PriorAuthDetail {
  const r = priorAuthDetailResponseSchema.safeParse(data)
  if (!r.success) {
    logZodFailure('PriorAuthDetail', r.error, data)
    if (isApiStrictMode()) {
      throw new Error('PriorAuthDetail response failed schema validation')
    }
  }
  return data as PriorAuthDetail
}

/** Validates audit trail JSON; strict mode throws on mismatch. */
export function parseAuditTrailResponse(data: unknown): AuditTrail {
  const r = auditTrailResponseSchema.safeParse(data)
  if (!r.success) {
    logZodFailure('AuditTrail', r.error, data)
    if (isApiStrictMode()) {
      throw new Error('AuditTrail response failed schema validation')
    }
  }
  return data as AuditTrail
}
