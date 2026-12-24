const fallbackApiUrl = 'http://127.0.0.1:8000'

export const env = {
  apiUrl: import.meta.env.VITE_API_URL ?? fallbackApiUrl,
  outboxOpsKey: import.meta.env.VITE_OUTBOX_OPS_KEY ?? '',
  outboxOpsRole: import.meta.env.VITE_OUTBOX_OPS_ROLE ?? '',
}
