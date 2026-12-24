export type OutboxDeadLetterDetail = {
  event_id: string
  topic: string
  attempts: number
  created_at: string
  next_attempt_at: string
  last_error: string | null
  payload_size: number
  payload_preview: string
  payload_truncated: boolean
}
