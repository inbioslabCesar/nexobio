export type LisMessageDetail = {
  record_id: string
  profile_id: string
  source_peer: string
  control_id: string
  message_type: string
  trigger_event: string
  received_at: string
  payload_size: number
  payload_preview: string
  payload_truncated: boolean
}
