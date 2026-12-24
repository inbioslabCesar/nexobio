export type LisGatewayHealth = {
  status: string
  storage_mode: string
  mllp_running: boolean
  mllp_host: string
  mllp_port: number
  profiles_count: number
  messages_count: number
  outbox_pending: number
  outbox_dead_letter: number
  delivery_enabled: boolean
  delivery_blocked: number
}
