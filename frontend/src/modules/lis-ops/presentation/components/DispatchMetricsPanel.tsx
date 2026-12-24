import type { DispatchOutboxResult } from '@/modules/lis-ops/domain/entities/DispatchOutboxResult'
import type { LisGatewayMetrics } from '@/modules/lis-ops/domain/entities/LisGatewayMetrics'

type Props = {
  metrics: LisGatewayMetrics | null
  lastDispatchResult: DispatchOutboxResult | null
  dispatching: boolean
  onDispatch: () => Promise<boolean>
}

function formatMs(value: number | null): string {
  if (value === null) {
    return '--'
  }
  return `${value.toFixed(2)} ms`
}

export function DispatchMetricsPanel({
  metrics,
  lastDispatchResult,
  dispatching,
  onDispatch,
}: Props) {
  return (
    <section className="card" aria-label="Dispatch metrics">
      <header className="card-header">
        <h2>Dispatch y latencia</h2>
        <p>Control manual del outbox y lectura de salud de entrega.</p>
      </header>

      <div className="button-row">
        <button className="button button-primary" type="button" onClick={() => void onDispatch()} disabled={dispatching}>
          {dispatching ? 'Despachando...' : 'Despachar outbox ahora'}
        </button>
        {lastDispatchResult && (
          <p className="muted-text">
            Ultimo lote: sent {lastDispatchResult.dispatched}, retried {lastDispatchResult.retried}, dead-letter {lastDispatchResult.dead_lettered}
          </p>
        )}
      </div>

      <div className="metrics-grid">
        <article>
          <span className="label">Attempts</span>
          <strong>{metrics?.dispatch_attempts_total ?? '--'}</strong>
        </article>
        <article>
          <span className="label">Sent</span>
          <strong>{metrics?.dispatch_sent_total ?? '--'}</strong>
        </article>
        <article>
          <span className="label">Retried</span>
          <strong>{metrics?.dispatch_retried_total ?? '--'}</strong>
        </article>
        <article>
          <span className="label">Dead-lettered</span>
          <strong>{metrics?.dispatch_dead_lettered_total ?? '--'}</strong>
        </article>
        <article>
          <span className="label">Latency avg</span>
          <strong>{formatMs(metrics?.dispatch_latency_avg_ms ?? null)}</strong>
        </article>
        <article>
          <span className="label">Latency max</span>
          <strong>{formatMs(metrics?.dispatch_latency_max_ms ?? null)}</strong>
        </article>
      </div>
    </section>
  )
}
