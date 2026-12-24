export type LisGatewayMetrics = {
  inbound_received_total: number
  inbound_rejected_total: number
  dispatch_sent_total: number
  dispatch_retried_total: number
  dispatch_dead_lettered_total: number
  dispatch_failed_total: number
  dispatch_attempts_total: number
  dispatch_latency_sum_ms: number
  dispatch_latency_avg_ms: number
  dispatch_latency_max_ms: number
  dispatch_latency_bucket_counts: Record<string, number>
  inbound_received_by_profile: Record<string, number>
  dispatch_sent_by_profile: Record<string, number>
  dispatch_retried_by_profile: Record<string, number>
  dispatch_dead_lettered_by_profile: Record<string, number>
  dispatch_outcome_by_transport: Record<string, Record<string, number>>
}
