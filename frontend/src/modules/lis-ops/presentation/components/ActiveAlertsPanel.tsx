import { useMemo, useState } from 'react'

import type { LisActiveAlert } from '@/modules/lis-ops/domain/entities/LisActiveAlert'

type Props = {
  items: LisActiveAlert[]
  includeSuppressed: boolean
  onIncludeSuppressedChange: (value: boolean) => void
}

function formatDate(value: string | null): string {
  if (!value) {
    return '-'
  }
  return new Date(value).toLocaleString()
}

function severityClassName(severity: string): string {
  const normalized = severity.toLowerCase()
  if (normalized === 'critical') {
    return 'sev-badge sev-critical'
  }
  if (normalized === 'warning') {
    return 'sev-badge sev-warning'
  }
  return 'sev-badge sev-info'
}

export function ActiveAlertsPanel({
  items,
  includeSuppressed,
  onIncludeSuppressedChange,
}: Props) {
  const [severityFilter, setSeverityFilter] = useState<'all' | 'critical' | 'warning' | 'info'>('all')
  const [search, setSearch] = useState('')

  const counters = useMemo(() => {
    let active = 0
    let suppressed = 0
    let critical = 0

    for (const item of items) {
      if (item.state === 'suppressed') {
        suppressed += 1
      } else if (item.state === 'active') {
        active += 1
      }
      if (item.severity.toLowerCase() === 'critical') {
        critical += 1
      }
    }

    return { active, suppressed, critical }
  }, [items])

  const filteredItems = useMemo(() => {
    const query = search.trim().toLowerCase()
    return items.filter((item) => {
      if (severityFilter !== 'all' && item.severity.toLowerCase() !== severityFilter) {
        return false
      }

      if (!query) {
        return true
      }

      const text = `${item.alertname} ${item.summary ?? ''} ${item.receiver_names.join(' ')}`.toLowerCase()
      return text.includes(query)
    })
  }, [items, search, severityFilter])

  return (
    <section className="card" aria-label="Alertas del servidor">
      <header className="card-header">
        <h2>Alertas del servidor</h2>
        <p>Solo aparecen si está instalado Alertmanager.</p>
      </header>

      <div className="alerts-toolbar">
        <div className="counter-row">
          <span className="counter-chip">Activas: {counters.active}</span>
          <span className="counter-chip">Suprimidas: {counters.suppressed}</span>
          <span className="counter-chip counter-chip-critical">Críticas: {counters.critical}</span>
        </div>

        <label className="checkbox-row">
          <input
            type="checkbox"
            checked={includeSuppressed}
            onChange={(event) => onIncludeSuppressedChange(event.target.checked)}
          />
          Incluir suprimidas
        </label>
      </div>

      <div className="alerts-filters">
        <select
          className="input"
          value={severityFilter}
          onChange={(event) =>
            setSeverityFilter(event.target.value as 'all' | 'critical' | 'warning' | 'info')
          }
        >
          <option value="all">Todas las severidades</option>
          <option value="critical">Solo críticas</option>
          <option value="warning">Solo advertencias</option>
          <option value="info">Solo informativas</option>
        </select>
        <input
          className="input"
          placeholder="Buscar por alerta, resumen o destinatario"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </div>

      {!filteredItems.length ? (
        <p className="muted-text">Sin alertas activas/suprimidas en este momento.</p>
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Severidad</th>
                <th>Estado</th>
                <th>Alerta</th>
                <th>Resumen</th>
                <th>Destinatario</th>
                <th>Inicio</th>
              </tr>
            </thead>
            <tbody>
              {filteredItems.map((item) => (
                <tr key={item.fingerprint}>
                  <td>
                    <span className={severityClassName(item.severity)}>{item.severity}</span>
                  </td>
                  <td>{item.state}</td>
                  <td className="mono">{item.alertname}</td>
                  <td>{item.summary ?? '-'}</td>
                  <td>{item.receiver_names.join(', ') || '-'}</td>
                  <td>{formatDate(item.starts_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
