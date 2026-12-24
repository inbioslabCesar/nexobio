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
    <section className="card" aria-label="Envío al laboratorio">
      <header className="card-header">
        <h2>Envío al laboratorio</h2>
        <p>Contadores desde que se encendió el servidor.</p>
      </header>

      <div className="button-row">
        <button className="button button-primary" type="button" onClick={() => void onDispatch()} disabled={dispatching}>
          {dispatching ? 'Enviando...' : 'Enviar pendientes ahora'}
        </button>
        {lastDispatchResult && (
          <p className="muted-text">
            Último envío: {lastDispatchResult.dispatched} enviados, {lastDispatchResult.retried} para reintentar, {lastDispatchResult.dead_lettered} no enviados
          </p>
        )}
      </div>

      <div className="metrics-grid">
        <article>
          <span className="label">Intentos</span>
          <strong>{metrics?.dispatch_attempts_total ?? '--'}</strong>
        </article>
        <article>
          <span className="label">Enviados</span>
          <strong>{metrics?.dispatch_sent_total ?? '--'}</strong>
        </article>
        <article>
          <span className="label">Reintentos</span>
          <strong>{metrics?.dispatch_retried_total ?? '--'}</strong>
        </article>
        <article>
          <span className="label">No enviados</span>
          <strong>{metrics?.dispatch_dead_lettered_total ?? '--'}</strong>
        </article>
        <article>
          <span className="label">Demora media</span>
          <strong>{formatMs(metrics?.dispatch_latency_avg_ms ?? null)}</strong>
        </article>
        <article>
          <span className="label">Demora máxima</span>
          <strong>{formatMs(metrics?.dispatch_latency_max_ms ?? null)}</strong>
        </article>
      </div>
    </section>
  )
}
