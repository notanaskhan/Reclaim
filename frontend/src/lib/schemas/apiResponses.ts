/**
 * Loose Zod schemas for high-traffic API responses. Catches structural drift
 * (missing ids, wrong types) while allowing extra keys the UI ignores.
 */
import { z } from 'zod'

export const priorAuthDetailResponseSchema = z
  .object({
    id: z.string(),
    status: z.string(),
    shafafiya_authorization_id: z.union([z.string(), z.null()]).optional(),
    authorization_type: z.string().optional(),
    encounter_type: z.union([z.number(), z.null()]).optional(),
    transaction_date: z.unknown().optional(),
    date_ordered: z.unknown().optional(),
    is_complaint: z.boolean().optional(),
    resubmission_type: z.union([z.string(), z.null()]).optional(),
    source_channel: z.string().optional(),
    sla_deadline: z.unknown().optional(),
    member: z.union([z.object({ id: z.string() }).passthrough(), z.null()]).optional(),
    policy: z.union([z.object({ id: z.string() }).passthrough(), z.null()]).optional(),
    provider: z.union([z.object({ id: z.string() }).passthrough(), z.null()]).optional(),
    diagnoses: z.array(z.object({ id: z.string() }).passthrough()).optional(),
    activities: z.array(z.object({ id: z.string() }).passthrough()),
    eligibility: z.unknown().optional(),
    latest_assessment: z.union([z.object({ id: z.string() }).passthrough(), z.null()]).optional(),
    authorisation_number: z.union([z.string(), z.null()]).optional(),
  })
  .passthrough()

export const auditEntryResponseSchema = z
  .object({
    id: z.string(),
    event_type: z.string(),
    actor_type: z.string(),
    occurred_at: z.union([z.string(), z.number()]),
  })
  .passthrough()

export const auditTrailResponseSchema = z
  .object({
    prior_request_id: z.string(),
    total_entries: z.number(),
    entries: z.array(auditEntryResponseSchema),
  })
  .passthrough()

export type PriorAuthDetailParsed = z.infer<typeof priorAuthDetailResponseSchema>
export type AuditTrailParsed = z.infer<typeof auditTrailResponseSchema>
