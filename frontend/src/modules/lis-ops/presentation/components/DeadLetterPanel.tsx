import { type FormEvent, useMemo, useState } from 'react'

import type { OutboxDeadLetterDetail } from '@/modules/lis-ops/domain/entities/OutboxDeadLetterDetail'
import type { OutboxDeadLetterItem } from '@/modules/lis-ops/domain/entities/OutboxDeadLetterItem'

type Props = {
  items: OutboxDeadLetterItem[]
  detail: OutboxDeadLetterDetail | null
  loadingDetail: boolean
  requeueing: boolean
  batchRequeueing: boolean
  requeueDispatching: boolean
  batchRequeueDispatching: boolean
  onLoadDetail: (eventId: string) => Promise<void>
  onRequeueItem: (eventId: string, actor: string, reason?: string) => Promise<boolean>
  onRequeueBatch: (
    profileId: string | null,
    limit: number,
    actor: string,
    reason?: string,
  ) => Promise<boolean>
  onRequeueAndDispatchItem: (eventId: string, actor: string, reason?: string) => Promise<boolean>
  onRequeueAndDispatchBatch: (
    profileId: string | null,
    limit: number,
    actor: string,
    reason?: string,
  ) => Promise<boolean>
}

function formatDate(value: string): string {
  const date = new Date(value)
  return date.toLocaleString()
}

export function DeadLetterPanel({
  items,
  detail,
  loadingDetail,
  requeueing,
  batchRequeueing,
  requeueDispatching,
  batchRequeueDispatching,
  onLoadDetail,
  onRequeueItem,
  onRequeueBatch,
  onRequeueAndDispatchItem,
  onRequeueAndDispatchBatch,
}: Props) {
  const [actor, setActor] = useState('frontend-ops')
  const [reason, setReason] = useState('operational_requeue')
  const [batchProfileId, setBatchProfileId] = useState('')
  const [batchLimit, setBatchLimit] = useState(25)

  const hasItems = items.length > 0

  const selectedEventId = useMemo(() => detail?.event_id ?? '', [detail])

  const handleItemRequeue = async (eventId: string) => {
    await onRequeueItem(eventId, actor, reason)
  }

  const handleBatchRequeueSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    await onRequeueBatch(batchProfileId || null, batchLimit, actor, reason)
  }

  const handleBatchRequeueAndDispatch = async () => {
    await onRequeueAndDispatchBatch(batchProfileId || null, batchLimit, actor, reason)
  }

  return (
    <section className="card" aria-label="Dead letter list">
      <header className="card-header">
        <h2>Dead-letter queue</h2>
        <p>Eventos no entregados por outbox con acciones de recuperacion operativa.</p>
      </header>

      <form className="batch-form" onSubmit={handleBatchRequeueSubmit}>
        <label>
          Actor
          <input value={actor} onChange={(event) => setActor(event.target.value)} className="input" />
        </label>
        <label>
          Motivo
          <input value={reason} onChange={(event) => setReason(event.target.value)} className="input" />
        </label>
        <label>
          Perfil (opcional)
          <input
            value={batchProfileId}
            onChange={(event) => setBatchProfileId(event.target.value)}
            placeholder="ej: hematologia-01"
            className="input"
          />
        </label>
        <label>
          Lote
          <input
            type="number"
            min={1}
            max={200}
            value={batchLimit}
            onChange={(event) => setBatchLimit(Number(event.target.value || 1))}
            className="input"
          />
        </label>
        <button className="button button-primary" type="submit" disabled={batchRequeueing}>
          {batchRequeueing ? 'Reencolando...' : 'Requeue por lote'}
        </button>
        <button
          className="button button-ghost"
          type="button"
          onClick={() => void handleBatchRequeueAndDispatch()}
          disabled={batchRequeueDispatching}
        >
          {batchRequeueDispatching ? 'Reencolando + despachando...' : 'Requeue + dispatch lote'}
        </button>
      </form>

      {!hasItems ? (
        <p className="muted-text">Sin eventos en dead-letter.</p>
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Event ID</th>
                <th>Topic</th>
                <th>Attempts</th>
                <th>Created</th>
                <th>Next attempt</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.event_id}>
                  <td className="mono">{item.event_id}</td>
                  <td className="mono">{item.topic}</td>
                  <td>{item.attempts}</td>
                  <td>{formatDate(item.created_at)}</td>
                  <td>{formatDate(item.next_attempt_at)}</td>
                  <td>
                    <div className="action-row">
                      <button
                        className="button button-ghost button-small"
                        type="button"
                        onClick={() => void onLoadDetail(item.event_id)}
                      >
                        {loadingDetail && selectedEventId === item.event_id ? 'Cargando...' : 'Ver detalle'}
                      </button>
                      <button
                        className="button button-primary button-small"
                        type="button"
                        onClick={() => void handleItemRequeue(item.event_id)}
                        disabled={requeueing}
                      >
                        {requeueing ? 'Reencolando...' : 'Requeue'}
                      </button>
                      <button
                        className="button button-ghost button-small"
                        type="button"
                        onClick={() => void onRequeueAndDispatchItem(item.event_id, actor, reason)}
                        disabled={requeueDispatching}
                      >
                        {requeueDispatching ? 'Requeue + dispatch...' : 'Requeue + dispatch'}
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {detail && (
        <article className="detail-box" aria-label="Dead letter detail">
          <h3>Detalle {detail.event_id}</h3>
          <p className="muted-text">
            Payload {detail.payload_size} bytes {detail.payload_truncated ? '(truncado)' : ''}
          </p>
          <pre className="payload-preview">{detail.payload_preview}</pre>
        </article>
      )}
    </section>
  )
}
