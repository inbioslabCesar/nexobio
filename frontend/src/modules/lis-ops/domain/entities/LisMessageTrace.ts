export type LisMessageTrace = {
  record_id: string
  profile_id: string
  source_peer: string
  control_id: string
  message_type: string
  trigger_event: string
  received_at: string
  kind: 'patient' | 'qc' | 'query' | ''
  sample_id: string
  results_count: number
  abnormal_count: number
  delivery: 'sent' | 'waiting' | 'failed' | 'none'
}
