import { useMemo, useState } from 'react'

import type { LisMessageDetail } from '@/modules/lis-ops/domain/entities/LisMessageDetail'
import type { LisMessageTrace } from '@/modules/lis-ops/domain/entities/LisMessageTrace'
import {
  type AlertLevel,
  isAbnormalObservation,
  resolveAlertLabel,
  resolveAlertLevel,
} from '@/modules/lis-ops/presentation/format/results'

type Props = {
  items: LisMessageTrace[]
  detail: LisMessageDetail | null
  loadingDetail: boolean
  onOpenDetail: (recordId: string) => Promise<void>
  onCloseDetail: () => void
}

type Hl7KeyField = {
  key: string
  label: string
  value: string
}

type Hl7SegmentView = {
  id: string
  segment: string
  line: string
  fields: Hl7KeyField[]
  abnormalFlag?: string
  alertLevel?: AlertLevel
  alertLabel?: string
  isAbnormal?: boolean
}

function formatDate(value: string): string {
  return new Date(value).toLocaleString()
}

export function RecentMessagesPanel({
  items,
  detail,
  loadingDetail,
  onOpenDetail,
  onCloseDetail,
}: Props) {
  const [profileFilter, setProfileFilter] = useState('all')
  const [messageTypeFilter, setMessageTypeFilter] = useState('all')
  const [search, setSearch] = useState('')
  const [copied, setCopied] = useState(false)
  const [technicalOnlyAbnormal, setTechnicalOnlyAbnormal] = useState(false)

  const profileOptions = useMemo(() => {
    return ['all', ...Array.from(new Set(items.map((item) => item.profile_id))).sort()]
  }, [items])

  const messageTypeOptions = useMemo(() => {
    return ['all', ...Array.from(new Set(items.map((item) => item.message_type))).sort()]
  }, [items])

  const filteredItems = useMemo(() => {
    const query = search.trim().toLowerCase()
    return items.filter((item) => {
      if (profileFilter !== 'all' && item.profile_id !== profileFilter) {
        return false
      }
      if (messageTypeFilter !== 'all' && item.message_type !== messageTypeFilter) {
        return false
      }
      if (!query) {
        return true
      }

      const text = `${item.control_id} ${item.profile_id} ${item.source_peer} ${item.trigger_event}`.toLowerCase()
      return text.includes(query)
    })
  }, [items, messageTypeFilter, profileFilter, search])

  const highlightedSegments = useMemo(() => {
    if (!detail) {
      return []
    }

    const rows = detail.payload_preview
      .split(/\r?\n|\r/g)
      .map((line) => line.trim())
      .filter((line) => line.length > 0)

    const fieldMap: Record<string, Array<{ index: number; label: string }>> = {
      MSH: [
        { index: 8, label: 'MSH-9 Message Type' },
        { index: 9, label: 'MSH-10 Control ID' },
        { index: 10, label: 'MSH-11 Processing ID' },
      ],
      PID: [
        { index: 3, label: 'PID-3 Patient ID' },
        { index: 5, label: 'PID-5 Patient Name' },
        { index: 7, label: 'PID-7 DOB' },
        { index: 8, label: 'PID-8 Sex' },
      ],
      OBR: [
        { index: 4, label: 'OBR-4 Universal Service ID' },
        { index: 7, label: 'OBR-7 Observation Date/Time' },
      ],
    }

    const fieldFallbackMap: Record<string, Record<number, number>> = {
      OBR: {
        7: 6,
      },
    }

    const getKeyFields = (segment: string, parts: string[]): Hl7KeyField[] => {
      const descriptors = fieldMap[segment]
      if (!descriptors) {
        return []
      }

      return descriptors
        .map((descriptor) => {
          const raw = (parts[descriptor.index] ?? '').trim()
          const fallbackIndex = fieldFallbackMap[segment]?.[descriptor.index]
          const fallback = fallbackIndex !== undefined ? (parts[fallbackIndex] ?? '').trim() : ''
          const value = raw || fallback
          return {
            key: `${segment}-${descriptor.index + 1}`,
            label: descriptor.label,
            value,
          }
        })
        .filter((item) => item.value.length > 0)
    }

    let obxPosition = 0

    return rows.map<Hl7SegmentView>((line, index) => {
      const segment = line.split('|')[0] || 'UNK'
      const parts = line.split('|')
      const observation = segment === 'OBX' ? detail.result?.observations[obxPosition++] : undefined
      const alertLevel = observation ? resolveAlertLevel(observation) : undefined
      const abnormalFlag = observation?.flags.join('~') || '-'
      const isAbnormal = observation ? isAbnormalObservation(observation) : false
      const keyFields = observation
        ? [
            { key: 'obx-name', label: 'Parametro', value: observation.name },
            { key: 'obx-value', label: 'Valor', value: observation.value },
            { key: 'obx-units', label: 'Unidades', value: observation.units },
            { key: 'obx-range', label: 'Rango', value: observation.reference_range },
          ].filter((item) => item.value.length > 0)
        : getKeyFields(segment, parts)

      return {
        id: `${segment}-${index}`,
        segment,
        line,
        fields: keyFields,
        abnormalFlag: segment === 'OBX' ? abnormalFlag : undefined,
        alertLevel,
        alertLabel: alertLevel ? resolveAlertLabel(alertLevel) : undefined,
        isAbnormal,
      }
    })
  }, [detail])

  const technicalMetrics = useMemo(() => {
    const obxRows = highlightedSegments.filter((row) => row.segment === 'OBX')
    const abnormalObxRows = obxRows.filter((row) => row.isAbnormal)
    return {
      obxTotal: obxRows.length,
      abnormalObx: abnormalObxRows.length,
    }
  }, [highlightedSegments])

  const technicalRows = useMemo(() => {
    if (!technicalOnlyAbnormal) {
      return highlightedSegments
    }

    return highlightedSegments.filter((row) => row.segment !== 'OBX' || row.isAbnormal)
  }, [highlightedSegments, technicalOnlyAbnormal])

  const copyPayload = async () => {
    if (!detail) {
      return
    }

    await navigator.clipboard.writeText(detail.payload_preview)
    setCopied(true)
    window.setTimeout(() => setCopied(false), 1200)
  }

  const downloadPayload = () => {
    if (!detail) {
      return
    }

    const blob = new Blob([detail.payload_preview], { type: 'text/plain;charset=utf-8' })
    const objectUrl = window.URL.createObjectURL(blob)
    const anchor = document.createElement('a')
    anchor.href = objectUrl
    anchor.download = `${detail.record_id}.hl7`
    anchor.click()
    window.URL.revokeObjectURL(objectUrl)
  }

  const segmentClassName = (segment: string) => {
    if (segment === 'MSH') return 'hl7-chip hl7-msh'
    if (segment === 'PID') return 'hl7-chip hl7-pid'
    if (segment === 'OBR') return 'hl7-chip hl7-obr'
    if (segment === 'OBX') return 'hl7-chip hl7-obx'
    return 'hl7-chip hl7-generic'
  }

  return (
    <section className="card" aria-label="Mensajes HL7">
      <header className="card-header">
        <h2>Mensajes HL7</h2>
        <p>Lo que envió cada equipo, tal como llegó.</p>
      </header>

      <div className="alerts-filters">
        <select className="input" value={profileFilter} onChange={(event) => setProfileFilter(event.target.value)}>
          {profileOptions.map((value) => (
            <option key={value} value={value}>
              {value === 'all' ? 'Todos los equipos' : value}
            </option>
          ))}
        </select>
        <select
          className="input"
          value={messageTypeFilter}
          onChange={(event) => setMessageTypeFilter(event.target.value)}
        >
          {messageTypeOptions.map((value) => (
            <option key={value} value={value}>
              {value === 'all' ? 'Todos los tipos' : value}
            </option>
          ))}
        </select>
        <input
          className="input"
          placeholder="Buscar por número de control, origen o evento"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </div>

      {!filteredItems.length ? (
        <p className="muted-text">No hay mensajes para los filtros seleccionados.</p>
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Hora</th>
                <th>Equipo</th>
                <th>Tipo</th>
                <th>Evento</th>
                <th>Control</th>
                <th>Origen</th>
                <th>Acciones</th>
              </tr>
            </thead>
            <tbody>
              {filteredItems.map((item) => (
                <tr key={item.record_id}>
                  <td>{formatDate(item.received_at)}</td>
                  <td className="mono">{item.profile_id}</td>
                  <td>{item.message_type}</td>
                  <td>{item.trigger_event}</td>
                  <td className="mono">{item.control_id || '-'}</td>
                  <td className="mono">{item.source_peer}</td>
                  <td>
                    <button
                      className="button button-ghost button-small"
                      type="button"
                      onClick={() => {
                        setCopied(false)
                        setTechnicalOnlyAbnormal(false)
                        void onOpenDetail(item.record_id)
                      }}
                    >
                      {loadingDetail && detail?.record_id === item.record_id ? 'Cargando...' : 'Ver HL7'}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {detail && (
        <div className="drawer-backdrop" role="presentation" onClick={onCloseDetail}>
          <aside
            className="drawer-panel"
            role="dialog"
            aria-label="Detalle de mensaje HL7"
            onClick={(event) => event.stopPropagation()}
          >
            <header className="drawer-header">
              <h3>Detalle HL7</h3>
              <button className="button button-ghost button-small" type="button" onClick={onCloseDetail}>
                Cerrar
              </button>
            </header>

            <p className="muted-text mono">Identificador: {detail.record_id}</p>

            <div className="drawer-grid">
              <article>
                <span className="label">Equipo</span>
                <strong className="mono">{detail.profile_id}</strong>
              </article>
              <article>
                <span className="label">Tipo</span>
                <strong>{detail.message_type}</strong>
              </article>
              <article>
                <span className="label">Evento</span>
                <strong>{detail.trigger_event}</strong>
              </article>
              <article>
                <span className="label">Control</span>
                <strong className="mono">{detail.control_id || '-'}</strong>
              </article>
            </div>

            <p className="muted-text">
              Tamaño: {detail.payload_size} bytes {detail.payload_truncated ? '(truncado)' : ''}
            </p>

            <div className="drawer-actions">
              <button className="button button-ghost button-small" type="button" onClick={() => void copyPayload()}>
                {copied ? 'Copiado' : 'Copiar mensaje'}
              </button>
              <button className="button button-primary button-small" type="button" onClick={downloadPayload}>
                Descargar .hl7
              </button>
            </div>

            <>
                <div className="technical-toolbar">
                  <label className="technical-filter-toggle">
                    <input
                      type="checkbox"
                      checked={technicalOnlyAbnormal}
                      onChange={(event) => setTechnicalOnlyAbnormal(event.target.checked)}
                    />
                    <span>Solo resultados fuera de rango</span>
                  </label>
                  <span className="muted-text">
                    Fuera de rango {technicalMetrics.abnormalObx}/{technicalMetrics.obxTotal}
                  </span>
                </div>

                {!technicalRows.length ? (
                  <p className="muted-text">No hay segmentos para el filtro actual.</p>
                ) : (
                <div className="hl7-segments" aria-label="Segmentos HL7">
                  {technicalRows.map((row) => (
                    <div className={`hl7-row ${row.isAbnormal ? 'hl7-row-abnormal' : ''}`} key={row.id}>
                      <div className="hl7-row-head">
                        <span className={segmentClassName(row.segment)}>{row.segment}</span>
                        {row.segment === 'OBX' && row.alertLevel && row.alertLabel && (
                          <span className={`clinical-flag-badge clinical-flag-${row.alertLevel}`}>{row.alertLabel}</span>
                        )}
                      </div>
                      <div>
                        <code className="hl7-line">{row.line}</code>
                        {!!row.fields.length && (
                          <div className="hl7-key-fields">
                            {row.fields.map((field) => (
                              <p key={field.key} className="hl7-key-field-item">
                                <strong>{field.label}:</strong> {field.value}
                              </p>
                            ))}
                          </div>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
                )}

                <pre className="payload-preview payload-preview-large">{detail.payload_preview}</pre>
            </>
          </aside>
        </div>
      )}
    </section>
  )
}
