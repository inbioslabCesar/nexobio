import type { LisGatewayHealth } from '@/modules/lis-ops/domain/entities/LisGatewayHealth'

type Props = {
  health: LisGatewayHealth | null
  lastUpdatedAt: Date | null
  loading: boolean
}

function formatLastUpdated(lastUpdatedAt: Date | null): string {
  if (lastUpdatedAt === null) {
    return 'Aún sin lectura'
  }
  return lastUpdatedAt.toLocaleTimeString()
}

export function GatewayOverview({ health, lastUpdatedAt, loading }: Props) {
  return (
    <section className="card card-overview" aria-label="Conexión de equipos">
      <header className="card-header">
        <h2>Conexión de equipos</h2>
        <p>Recepción y cola de envío.</p>
      </header>

      <div className="status-line">
        <span className={`pill ${health?.mllp_running ? 'pill-ok' : 'pill-off'}`}>
          {health?.mllp_running ? 'Recibiendo' : 'Sin recibir'}
        </span>
        <span className="muted-text">{loading ? 'Actualizando...' : `Última lectura ${formatLastUpdated(lastUpdatedAt)}`}</span>
      </div>

      <div className="overview-grid">
        <article>
          <span className="label">Almacenamiento</span>
          <strong>{health?.storage_mode ?? '--'}</strong>
        </article>
        <article>
          <span className="label">Dirección de recepción</span>
          <strong>{health ? `${health.mllp_host}:${health.mllp_port}` : '--'}</strong>
        </article>
        <article>
          <span className="label">Modelos configurados</span>
          <strong>{health?.profiles_count ?? '--'}</strong>
        </article>
        <article>
          <span className="label">Mensajes recibidos</span>
          <strong>{health?.messages_count ?? '--'}</strong>
        </article>
        <article>
          <span className="label">Por enviar</span>
          <strong>{health?.outbox_pending ?? '--'}</strong>
        </article>
        <article>
          <span className="label">No enviados</span>
          <strong>{health?.outbox_dead_letter ?? '--'}</strong>
        </article>
      </div>
    </section>
  )
}
