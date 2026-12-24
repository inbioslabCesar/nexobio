import { useMemo, useState } from 'react'

import type { LisMessageDetail } from '@/modules/lis-ops/domain/entities/LisMessageDetail'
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
      OBX: [
        { index: 3, label: 'OBX-3 Observation ID' },
        { index: 5, label: 'OBX-5 Observation Value' },
        { index: 6, label: 'OBX-6 Units' },
        { index: 7, label: 'OBX-7 Reference Range' },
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

    const parseComparableNumber = (value: string): number | null => {
      const match = value.match(/-?\d+(?:[.,]\d+)?/)
      if (!match) {
        return null
      }
      const parsed = Number(match[0].replace(',', '.'))
      return Number.isFinite(parsed) ? parsed : null
    }

    const isOutOfRange = (value: string, referenceRange: string): boolean => {
      const current = parseComparableNumber(value)
      if (current === null) {
        return false
      }

      const between = referenceRange.match(/(-?\d+(?:[.,]\d+)?)\s*-\s*(-?\d+(?:[.,]\d+)?)/)
      if (between) {
        const min = Number(between[1].replace(',', '.'))
        const max = Number(between[2].replace(',', '.'))
        return Number.isFinite(min) && Number.isFinite(max) ? current < min || current > max : false
      }

      const lower = referenceRange.match(/^\s*[<>]=?\s*(-?\d+(?:[.,]\d+)?)/)
      if (lower) {
        const limit = Number(lower[1].replace(',', '.'))
        if (!Number.isFinite(limit)) {
          return false
        }
        if (referenceRange.includes('<')) {
          return current >= limit
        }
        if (referenceRange.includes('>')) {
          return current <= limit
        }
      }

      return false
    }

    const resolveAlertLevel = (flag: string, isOutOfRangeValue: boolean): AlertLevel => {
      const normalizedFlag = flag.toUpperCase()

      if (normalizedFlag === 'HH' || normalizedFlag === 'LL' || normalizedFlag === 'AA') {
        return 'critical'
      }
      if (normalizedFlag === 'H' || normalizedFlag === 'A') {
        return 'high'
      }
      if (normalizedFlag === 'L') {
        return 'low'
      }
      if (normalizedFlag === 'N') {
        return 'normal'
      }
      if (isOutOfRangeValue) {
        return 'high'
      }
      return 'unknown'
    }

    const resolveAlertLabel = (level: AlertLevel): string => {
      if (level === 'critical') return 'Critico'
      if (level === 'high') return 'Alto'
      if (level === 'low') return 'Bajo'
      if (level === 'normal') return 'Normal'
      return 'Sin dato'
    }

    return rows.map<Hl7SegmentView>((line, index) => {
      const segment = line.split('|')[0] || 'UNK'
      const parts = line.split('|')
      const value = (parts[5] ?? '-').trim() || '-'
      const referenceRange = (parts[7] ?? '-').trim() || '-'
      const abnormalFlag = (parts[8] ?? '-').trim() || '-'
      const derivedOutOfRange = segment === 'OBX' ? isOutOfRange(value, referenceRange) : false
      const alertLevel = segment === 'OBX' ? resolveAlertLevel(abnormalFlag, derivedOutOfRange) : undefined
      const isAbnormal = segment === 'OBX' ? alertLevel !== 'normal' && alertLevel !== 'unknown' : false

      return {
        id: `${segment}-${index}`,
        segment,
        line,
        fields: getKeyFields(segment, parts),
        abnormalFlag: segment === 'OBX' ? abnormalFlag : undefined,
        alertLevel,
        alertLabel: alertLevel ? resolveAlertLabel(alertLevel) : undefined,
        isAbnormal,
      }
    })
  }, [detail])

  const clinicalSummary = useMemo<ClinicalSummary | null>(() => {
    if (!detail) {
      return null
    }

    const lines = detail.payload_preview
      .split(/\r?\n|\r/g)
      .map((line) => line.trim())
      .filter((line) => line.length > 0)

    const msh = lines.find((line) => line.startsWith('MSH|'))?.split('|') ?? []
    const pid = lines.find((line) => line.startsWith('PID|'))?.split('|') ?? []

    const normalize = (value: string) => value.replace(/\^/g, ' ').trim()

    const parseComparableNumber = (value: string): number | null => {
      const match = value.match(/-?\d+(?:[.,]\d+)?/)
      if (!match) {
        return null
      }
      const parsed = Number(match[0].replace(',', '.'))
      return Number.isFinite(parsed) ? parsed : null
    }

    const isOutOfRange = (value: string, referenceRange: string): boolean => {
      const current = parseComparableNumber(value)
      if (current === null) {
        return false
      }

      const between = referenceRange.match(/(-?\d+(?:[.,]\d+)?)\s*-\s*(-?\d+(?:[.,]\d+)?)/)
      if (between) {
        const min = Number(between[1].replace(',', '.'))
        const max = Number(between[2].replace(',', '.'))
        return Number.isFinite(min) && Number.isFinite(max) ? current < min || current > max : false
      }

      const lower = referenceRange.match(/^\s*[<>]=?\s*(-?\d+(?:[.,]\d+)?)/)
      if (lower) {
        const limit = Number(lower[1].replace(',', '.'))
        if (!Number.isFinite(limit)) {
          return false
        }
        if (referenceRange.includes('<')) {
          return current >= limit
        }
        if (referenceRange.includes('>')) {
          return current <= limit
        }
      }

      return false
    }

    const resolveAlertLevel = (flag: string, isOutOfRangeValue: boolean): ClinicalResult['alertLevel'] => {
      const normalizedFlag = flag.toUpperCase()

      if (normalizedFlag === 'HH' || normalizedFlag === 'LL' || normalizedFlag === 'AA') {
        return 'critical'
      }
      if (normalizedFlag === 'H' || normalizedFlag === 'A') {
        return 'high'
      }
      if (normalizedFlag === 'L') {
        return 'low'
      }
      if (normalizedFlag === 'N') {
        return 'normal'
      }
      if (isOutOfRangeValue) {
        return 'high'
      }
      if (normalizedFlag === '-' || normalizedFlag.length === 0) {
        return 'unknown'
      }
      return 'unknown'
    }

    const resolveAlertLabel = (level: ClinicalResult['alertLevel']): string => {
      if (level === 'critical') return 'Critico'
      if (level === 'high') return 'Alto'
      if (level === 'low') return 'Bajo'
      if (level === 'normal') return 'Normal'
      return 'Sin dato'
    }

    const alertPriority: Record<ClinicalResult['alertLevel'], number> = {
      critical: 0,
      high: 1,
      low: 2,
      normal: 3,
      unknown: 4,
    }

    const panels: ClinicalPanel[] = []
    let activePanel: ClinicalPanel | null = null
    let obxIndex = 0

    const startPanel = (serviceId: string, observationDate: string) => {
      const panel: ClinicalPanel = {
        id: `obr-${panels.length}`,
        serviceId: serviceId || `Panel ${panels.length + 1}`,
        observationDate: observationDate || '-',
        results: [],
      }
      panels.push(panel)
      activePanel = panel
    }

    lines.forEach((line) => {
      if (line.startsWith('OBR|')) {
        const parts = line.split('|')
        startPanel(normalize(parts[4] ?? '-'), (parts[7] ?? parts[6] ?? '-').trim() || '-')
        return
      }

      if (!line.startsWith('OBX|')) {
        return
      }

      if (!activePanel) {
        startPanel('-', '-')
      }

      const parts = line.split('|')
      const value = (parts[5] ?? '-').trim() || '-'
      const referenceRange = (parts[7] ?? '-').trim() || '-'
      const abnormalFlag = (parts[8] ?? '-').trim() || '-'
      const hasAbnormalFlag = abnormalFlag !== '-' && abnormalFlag.toUpperCase() !== 'N'
      const derivedOutOfRange = isOutOfRange(value, referenceRange)
      const alertLevel = resolveAlertLevel(abnormalFlag, derivedOutOfRange)

      activePanel!.results.push({
        id: `obx-${obxIndex}`,
        observationId: normalize(parts[3] ?? '-'),
        value,
        units: normalize(parts[6] ?? '-'),
        referenceRange,
        abnormalFlag,
        alertLevel,
        alertLabel: resolveAlertLabel(alertLevel),
        isAbnormal: hasAbnormalFlag || derivedOutOfRange,
        status: (parts[11] ?? '-').trim() || '-',
      })
      obxIndex += 1
    })

    panels.forEach((panel) => {
      panel.results.sort((a, b) => {
        const byPriority = alertPriority[a.alertLevel] - alertPriority[b.alertLevel]
        if (byPriority !== 0) {
          return byPriority
        }
        return a.observationId.localeCompare(b.observationId)
      })
    })

    return {
      messageType: normalize(msh[8] ?? '-'),
      controlId: (msh[9] ?? detail.control_id ?? '-').trim() || '-',
      patientId: normalize(pid[3] ?? '-'),
      patientName: normalize(pid[5] ?? '-'),
      patientDob: (pid[7] ?? '-').trim() || '-',
      patientSex: (pid[8] ?? '-').trim() || '-',
      panels,
    }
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
                  <p className="muted-text">Sin segmentos OBX visibles en payload preview.</p>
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
