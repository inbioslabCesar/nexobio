export type OutboxDeadLetterItem = {
  event_id: string
  topic: string
  attempts: number
  created_at: string
  next_attempt_at: string
  last_error: string | null
}
