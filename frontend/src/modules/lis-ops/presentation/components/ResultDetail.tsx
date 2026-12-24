import type { LisMessageDetail } from '@/modules/lis-ops/domain/entities/LisMessageDetail'
import type { LisMessageTrace } from '@/modules/lis-ops/domain/entities/LisMessageTrace'
import { DELIVERY_LABELS, equipmentName, formatDateTime, testName } from '@/modules/lis-ops/presentation/format/labels'
import { alertPriority, resolveAlertLabel, resolveAlertLevel } from '@/modules/lis-ops/presentation/format/results'

type Props = {
  detail: LisMessageDetail
  delivery: LisMessageTrace['delivery']
  onClose: () => void
}

export function ResultDetail({ detail, delivery, onClose }: Props) {
  const result = detail.result
  const rows = (result?.observations ?? [])
    .filter((observation) => !observation.is_image)
    .map((observation) => ({ observation, level: resolveAlertLevel(observation) }))
    .sort((a, b) => alertPriority[a.level] - alertPriority[b.level])
  const graphs = result?.observations.filter((observation) => observation.image) ?? []

  return (
    <div className="drawer-backdrop" role="presentation" onClick={onClose}>
      <aside
        className="drawer-panel"
        role="dialog"
        aria-label="Resultado de la muestra"
        onClick={(event) => event.stopPropagation()}
      >
        <header className="drawer-header">
          <h3>{result?.kind === 'qc' ? 'Control de calidad' : `Muestra ${result?.sample_id || 'sin código'}`}</h3>
          <button className="button button-ghost button-small" type="button" onClick={onClose}>
            Cerrar
          </button>
        </header>

        <div className="drawer-grid">
          <article>
            <span className="label">Equipo</span>
            <strong>{equipmentName(detail.profile_id)}</strong>
          </article>
          <article>
            <span className="label">Recibido</span>
            <strong>{formatDateTime(detail.received_at)}</strong>
          </article>
          <article>
            <span className="label">Envío al laboratorio</span>
            <strong>{DELIVERY_LABELS[delivery]}</strong>
          </article>
          {result?.patient_name && (
            <article>
              <span className="label">Paciente (escrito en el equipo)</span>
              <strong>{result.patient_name}</strong>
            </article>
          )}
        </div>

        {!rows.length ? (
          <p className="muted-text">El equipo no envió resultados en este mensaje.</p>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Examen</th>
                  <th>Valor</th>
                  <th>Unidad</th>
                  <th>Referencia</th>
                  <th>Estado</th>
                </tr>
              </thead>
              <tbody>
                {rows.map(({ observation, level }, index) => (
                  <tr
                    key={index}
                    className={level === 'normal' || level === 'unknown' ? '' : 'clinical-result-abnormal'}
                  >
                    <td>{testName(observation.code, observation.name)}</td>
                    <td className="mono">{observation.value || '-'}</td>
                    <td>{observation.units || '-'}</td>
                    <td>{observation.reference_range || '-'}</td>
                    <td>
                      <span className={`clinical-flag-badge clinical-flag-${level}`}>{resolveAlertLabel(level)}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {graphs.length > 0 && (
          <section className="clinical-panel">
            <header className="clinical-panel-header">
              <h4>Gráficas</h4>
            </header>
            <div className="clinical-graphs">
              {graphs.map((graph) => (
                <figure key={graph.code}>
                  <img src={graph.image} alt={graph.name} />
                  <figcaption className="muted-text">{graph.name}</figcaption>
                </figure>
              ))}
            </div>
          </section>
        )}
      </aside>
    </div>
  )
}
