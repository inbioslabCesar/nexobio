import { useState } from 'react'

import type { LisMessageDetail } from '@/modules/lis-ops/domain/entities/LisMessageDetail'
import type { LisMessageTrace } from '@/modules/lis-ops/domain/entities/LisMessageTrace'
import { ResultDetail } from '@/modules/lis-ops/presentation/components/ResultDetail'
import { DELIVERY_LABELS, equipmentName, formatDateTime } from '@/modules/lis-ops/presentation/format/labels'

type Props = {
  items: LisMessageTrace[]
  detail: LisMessageDetail | null
  retrying: boolean
  onOpenDetail: (recordId: string) => Promise<void>
  onCloseDetail: () => void
  onRetry: (recordId: string) => void
}

function summary(item: LisMessageTrace): string {
  if (item.kind === 'query') return 'Consulta del equipo'
  if (!item.results_count) return 'Sin resultados'
  const text = item.abnormal_count ? `${item.abnormal_count} fuera de rango` : 'Todo en rango'
  return item.kind === 'qc' ? `Control de calidad · ${text}` : text
}

export function ResultsPanel({ items, detail, retrying, onOpenDetail, onCloseDetail, onRetry }: Props) {
  const [search, setSearch] = useState('')
  const query = search.trim()
  const rows = query ? items.filter((item) => item.sample_id.includes(query)) : items

  return (
    <section className="card" aria-label="Resultados recientes">
      <header className="card-header results-header">
        <h2>Resultados recientes</h2>
        <input
          className="input"
          inputMode="numeric"
          placeholder="Buscar código de muestra"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </header>

      {!rows.length ? (
        <p className="muted-text">
          {query ? 'No hay muestras con ese código.' : 'Todavía no hay resultados. Aparecerán solos cuando el equipo envíe uno.'}
        </p>
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Hora</th>
                <th>Muestra</th>
                <th>Equipo</th>
                <th>Resultado</th>
                <th>Envío al laboratorio</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {rows.map((item) => (
                <tr key={item.record_id}>
                  <td>{formatDateTime(item.received_at)}</td>
                  <td className="mono">{item.sample_id || <span className="text-warn">⚠ Sin código</span>}</td>
                  <td>{equipmentName(item.profile_id)}</td>
                  <td className={item.abnormal_count ? 'text-warn' : ''}>{summary(item)}</td>
                  <td className={`delivery-${item.delivery}`}>{DELIVERY_LABELS[item.delivery]}</td>
                  <td className="action-row">
                    <button
                      className="button button-ghost button-small"
                      type="button"
                      onClick={() => void onOpenDetail(item.record_id)}
                    >
                      Ver resultado
                    </button>
                    {item.delivery === 'failed' && (
                      <button
                        className="button button-primary button-small"
                        type="button"
                        disabled={retrying}
                        onClick={() => onRetry(item.record_id)}
                      >
                        Reintentar
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {detail && (
        <ResultDetail
          detail={detail}
          delivery={items.find((item) => item.record_id === detail.record_id)?.delivery ?? 'none'}
          onClose={onCloseDetail}
        />
      )}
    </section>
  )
}
