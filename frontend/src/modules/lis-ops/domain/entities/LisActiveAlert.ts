export type LisActiveAlert = {
  alertname: string
  severity: string
  state: string
  fingerprint: string
  starts_at: string | null
  ends_at: string | null
  summary: string | null
  description: string | null
  labels: Record<string, string>
  receiver_names: string[]
}
