export type DispatchOutboxResult = {
  dispatched: number
  retried: number
  dead_lettered: number
}
