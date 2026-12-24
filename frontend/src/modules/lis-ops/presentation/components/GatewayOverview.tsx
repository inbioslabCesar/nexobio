import type { LisGatewayHealth } from '@/modules/lis-ops/domain/entities/LisGatewayHealth'

type Props = {
  health: LisGatewayHealth | null
  lastUpdatedAt: Date | null
  loading: boolean
}

function formatLastUpdated(lastUpdatedAt: Date | null): string {
  if (lastUpdatedAt === null) {
    return 'Aun sin lectura'
  }
  return lastUpdatedAt.toLocaleTimeString()
}

export function GatewayOverview({ health, lastUpdatedAt, loading }: Props) {
  return (
    <section className="card card-overview" aria-label="Gateway overview">
      <header className="card-header">
        <h2>Gateway HL7</h2>
        <p>Estado operativo y capacidad de cola en tiempo real.</p>
      </header>

      <div className="status-line">
        <span className={`pill ${health?.mllp_running ? 'pill-ok' : 'pill-off'}`}>
          {health?.mllp_running ? 'MLLP online' : 'MLLP offline'}
        </span>
        <span className="muted-text">{loading ? 'Refrescando...' : `Ultima lectura ${formatLastUpdated(lastUpdatedAt)}`}</span>
      </div>

      <div className="overview-grid">
        <article>
          <span className="label">Storage</span>
          <strong>{health?.storage_mode ?? '--'}</strong>
        </article>
        <article>
          <span className="label">Host</span>
          <strong>{health ? `${health.mllp_host}:${health.mllp_port}` : '--'}</strong>
        </article>
        <article>
          <span className="label">Profiles</span>
          <strong>{health?.profiles_count ?? '--'}</strong>
        </article>
        <article>
          <span className="label">Messages</span>
          <strong>{health?.messages_count ?? '--'}</strong>
        </article>
        <article>
          <span className="label">Outbox pending</span>
          <strong>{health?.outbox_pending ?? '--'}</strong>
        </article>
        <article>
          <span className="label">Outbox DLQ</span>
          <strong>{health?.outbox_dead_letter ?? '--'}</strong>
        </article>
      </div>
    </section>
  )
}
