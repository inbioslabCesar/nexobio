export type OutboxAuditAction = {
  action_id: string
  action: string
  actor: string
  reason: string | null
  event_id: string | null
  profile_id: string | null
  affected_count: number
  created_at: string
}
