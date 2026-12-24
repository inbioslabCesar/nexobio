import { useMemo, useState } from 'react'

import type { LisMessageDetail, LisObservation } from '@/modules/lis-ops/domain/entities/LisMessageDetail'
import type { LisMessageTrace } from '@/modules/lis-ops/domain/entities/LisMessageTrace'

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

type AlertLevel = 'critical' | 'high' | 'low' | 'normal' | 'unknown'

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

type ClinicalResult = {
  id: string
  observationId: string
  value: string
  units: string
  referenceRange: string
  abnormalFlag: string
  alertLevel: AlertLevel
  alertLabel: string
  isAbnormal: boolean
  status: string
}

type ClinicalPanel = {
  id: string
  serviceId: string
  observationDate: string
  results: ClinicalResult[]
}

type ClinicalSummary = {
  messageType: string
  controlId: string
  patientId: string
  patientName: string
  patientDob: string
  patientSex: string
  panels: ClinicalPanel[]
}

const alertPriority: Record<AlertLevel, number> = {
  critical: 0,
  high: 1,
  low: 2,
  normal: 3,
  unknown: 4,
}

function resolveAlertLevel(observation: LisObservation): AlertLevel {
  const flags = observation.flags
  if (flags.some((flag) => flag === 'HH' || flag === 'LL' || flag === 'AA')) return 'critical'
  if (flags.includes('H')) return 'high'
  if (flags.includes('L')) return 'low'
  if (flags.includes('A')) return 'high'
  if (flags.includes('N')) return 'normal'
  if (observation.out_of_range) return observation.out_of_range
  // Analyzers flag only what is abnormal: a number inside a numeric range is normal.
  const comparable =
    /^\s*-?\d+(\.\d+)?\s*-\s*-?\d+(\.\d+)?\s*$/.test(observation.reference_range) &&
    observation.value.trim() !== '' &&
    Number.isFinite(Number(observation.value))
  return comparable ? 'normal' : 'unknown'
}

function isAbnormalObservation(observation: LisObservation): boolean {
  return observation.out_of_range !== null || observation.flags.some((flag) => flag !== 'N')
}

function resolveAlertLabel(level: AlertLevel): string {
  if (level === 'critical') return 'Critico'
  if (level === 'high') return 'Alto'
  if (level === 'low') return 'Bajo'
  if (level === 'normal') return 'Normal'
  return 'Sin dato'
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
  const [detailViewMode, setDetailViewMode] = useState<'clinical' | 'technical'>('clinical')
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

  const clinicalSummary = useMemo<ClinicalSummary | null>(() => {
    const result = detail?.result
    if (!detail || !result) {
      return null
    }

    const results = result.observations
      .filter((observation) => !observation.is_image)
      .map((observation, index): ClinicalResult => {
        const alertLevel = resolveAlertLevel(observation)
        return {
          id: `obx-${index}`,
          observationId: observation.name || observation.code || '-',
          value: observation.value || '-',
          units: observation.units || '-',
          referenceRange: observation.reference_range || '-',
          abnormalFlag: observation.flags.join('~') || '-',
          alertLevel,
          alertLabel: resolveAlertLabel(alertLevel),
          isAbnormal: isAbnormalObservation(observation),
          status: observation.status || '-',
        }
      })
      .sort(
        (a, b) =>
          alertPriority[a.alertLevel] - alertPriority[b.alertLevel] ||
          a.observationId.localeCompare(b.observationId),
      )

    const service =
      result.kind === 'qc' ? 'Control de calidad' : result.service || `Muestra ${result.sample_id}`

    return {
      messageType: detail.message_type,
      controlId: detail.control_id || '-',
      patientId: result.patient_id,
      patientName: result.patient_name,
      patientDob: result.patient_birth_date,
      patientSex: result.patient_sex,
      panels: [
        { id: 'panel', serviceId: service, observationDate: result.observed_at || '-', results },
      ],
    }
  }, [detail])

  const graphs = detail?.result?.observations.filter((observation) => observation.image) ?? []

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
    <section className="card" aria-label="Recent HL7 messages">
      <header className="card-header">
        <h2>Trazas HL7 recientes</h2>
        <p>Monitoreo en vivo de mensajes recibidos para diagnostico rapido por equipo/perfil.</p>
      </header>

      <div className="alerts-filters">
        <select className="input" value={profileFilter} onChange={(event) => setProfileFilter(event.target.value)}>
          {profileOptions.map((value) => (
            <option key={value} value={value}>
              {value === 'all' ? 'Todos los perfiles' : value}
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
          placeholder="Buscar control_id, source_peer o trigger"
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
                <th>Profile</th>
                <th>Type</th>
                <th>Trigger</th>
                <th>Control ID</th>
                <th>Source</th>
                <th>Actions</th>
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
                        setDetailViewMode('clinical')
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

            <p className="muted-text mono">record_id: {detail.record_id}</p>

            <div className="drawer-grid">
              <article>
                <span className="label">Profile</span>
                <strong className="mono">{detail.profile_id}</strong>
              </article>
              <article>
                <span className="label">Type</span>
                <strong>{detail.message_type}</strong>
              </article>
              <article>
                <span className="label">Trigger</span>
                <strong>{detail.trigger_event}</strong>
              </article>
              <article>
                <span className="label">Control ID</span>
                <strong className="mono">{detail.control_id || '-'}</strong>
              </article>
            </div>

            <p className="muted-text">
              Payload {detail.payload_size} bytes {detail.payload_truncated ? '(truncado)' : ''}
            </p>

            <div className="drawer-actions">
              <button className="button button-ghost button-small" type="button" onClick={() => void copyPayload()}>
                {copied ? 'Copiado' : 'Copiar payload'}
              </button>
              <button className="button button-primary button-small" type="button" onClick={downloadPayload}>
                Descargar .hl7
              </button>
            </div>

            <div className="view-toggle" role="tablist" aria-label="Modo de lectura HL7">
              <button
                type="button"
                className={`button button-small ${detailViewMode === 'clinical' ? 'button-primary' : 'button-ghost'}`}
                onClick={() => setDetailViewMode('clinical')}
              >
                Resumen clinico
              </button>
              <button
                type="button"
                className={`button button-small ${detailViewMode === 'technical' ? 'button-primary' : 'button-ghost'}`}
                onClick={() => setDetailViewMode('technical')}
              >
                Vista tecnica HL7
              </button>
            </div>

            {detailViewMode === 'clinical' && clinicalSummary && (
              <section className="clinical-summary" aria-label="Resumen clinico HL7">
                <div className="drawer-grid">
                  <article>
                    <span className="label">Message type</span>
                    <strong>{clinicalSummary.messageType}</strong>
                  </article>
                  <article>
                    <span className="label">Control ID</span>
                    <strong className="mono">{clinicalSummary.controlId}</strong>
                  </article>
                  <article>
                    <span className="label">Paciente</span>
                    <strong>{clinicalSummary.patientName || '-'}</strong>
                    <small className="muted-text mono">{clinicalSummary.patientId || '-'}</small>
                  </article>
                  <article>
                    <span className="label">DOB / Sex</span>
                    <strong>
                      {clinicalSummary.patientDob || '-'} / {clinicalSummary.patientSex || '-'}
                    </strong>
                  </article>
                  <article>
                    <span className="label">Servicio</span>
                    <strong>{clinicalSummary.panels[0]?.serviceId || '-'}</strong>
                  </article>
                  <article>
                    <span className="label">Fecha observacion</span>
                    <strong>{clinicalSummary.panels[0]?.observationDate || '-'}</strong>
                  </article>
                </div>

                {!clinicalSummary.panels.some((panel) => panel.results.length > 0) ? (
                  <p className="muted-text">El mensaje no trae resultados.</p>
                ) : (
                  clinicalSummary.panels.map((panel) => (
                    <section key={panel.id} className="clinical-panel">
                      <header className="clinical-panel-header">
                        <h4>{panel.serviceId || 'Panel'}</h4>
                        <p className="muted-text">{panel.observationDate || '-'}</p>
                      </header>
                      <div className="table-wrap">
                        <table className="table">
                          <thead>
                            <tr>
                              <th>Observation ID</th>
                              <th>Value</th>
                              <th>Units</th>
                              <th>Range</th>
                              <th>Flag</th>
                              <th>Status</th>
                            </tr>
                          </thead>
                          <tbody>
                            {panel.results.map((result) => (
                              <tr key={result.id} className={result.isAbnormal ? 'clinical-result-abnormal' : ''}>
                                <td>{result.observationId}</td>
                                <td className="mono">{result.value}</td>
                                <td>{result.units}</td>
                                <td>{result.referenceRange}</td>
                                <td>
                                  <span className={`clinical-flag-badge clinical-flag-${result.alertLevel}`}>
                                    {result.alertLabel}
                                  </span>
                                  <span className="muted-text mono"> {result.abnormalFlag}</span>
                                </td>
                                <td>{result.status}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </section>
                  ))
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
              </section>
            )}

            {detailViewMode === 'technical' && (
              <>
                <div className="technical-toolbar">
                  <label className="technical-filter-toggle">
                    <input
                      type="checkbox"
                      checked={technicalOnlyAbnormal}
                      onChange={(event) => setTechnicalOnlyAbnormal(event.target.checked)}
                    />
                    <span>Solo OBX anormales</span>
                  </label>
                  <span className="muted-text">
                    OBX anormales {technicalMetrics.abnormalObx}/{technicalMetrics.obxTotal}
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
            )}
          </aside>
        </div>
      )}
    </section>
  )
}
