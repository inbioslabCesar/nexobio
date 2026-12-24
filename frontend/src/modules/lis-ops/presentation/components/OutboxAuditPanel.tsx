import type { OutboxAuditAction } from '@/modules/lis-ops/domain/entities/OutboxAuditAction'

type Props = {
  items: OutboxAuditAction[]
}

function formatDate(value: string): string {
  return new Date(value).toLocaleString()
}

export function OutboxAuditPanel({ items }: Props) {
  return (
    <section className="card" aria-label="Outbox audit">
      <header className="card-header">
        <h2>Auditoria de outbox</h2>
        <p>Ultimas acciones de requeue para trazabilidad operativa.</p>
      </header>

      {!items.length ? (
        <p className="muted-text">Sin acciones registradas.</p>
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Fecha</th>
                <th>Accion</th>
                <th>Actor</th>
                <th>Afectados</th>
                <th>Event</th>
                <th>Profile</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.action_id}>
                  <td>{formatDate(item.created_at)}</td>
                  <td>{item.action}</td>
                  <td>{item.actor}</td>
                  <td>{item.affected_count}</td>
                  <td className="mono">{item.event_id ?? '-'}</td>
                  <td className="mono">{item.profile_id ?? '-'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
