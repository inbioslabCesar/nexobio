import { type FormEvent, useMemo } from 'react'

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
  const actor = 'soporte'
  const reason = 'reintento'
  const batchLimit = 25

  const hasItems = items.length > 0

  const selectedEventId = useMemo(() => detail?.event_id ?? '', [detail])

  const handleItemRequeue = async (eventId: string) => {
    await onRequeueItem(eventId, actor, reason)
  }

  const handleBatchRequeueSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    await onRequeueBatch(null, batchLimit, actor, reason)
  }

  const handleBatchRequeueAndDispatch = async () => {
    await onRequeueAndDispatchBatch(null, batchLimit, actor, reason)
  }

  return (
    <section className="card" aria-label="Resultados no enviados">
      <header className="card-header">
        <h2>Resultados que no se pudieron enviar</h2>
        <p>El sistema de destino los rechazó o se agotaron los intentos.</p>
      </header>

      <form className="batch-form" onSubmit={handleBatchRequeueSubmit}>
        <button className="button button-primary" type="submit" disabled={batchRequeueing}>
          {batchRequeueing ? 'Reintentando...' : 'Volver a poner en cola'}
        </button>
        <button
          className="button button-ghost"
          type="button"
          onClick={() => void handleBatchRequeueAndDispatch()}
          disabled={batchRequeueDispatching}
        >
          {batchRequeueDispatching ? 'Reintentando...' : 'Reintentar todos'}
        </button>
      </form>

      {!hasItems ? (
        <p className="muted-text">No hay resultados sin enviar.</p>
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Identificador</th>
                <th>Tipo</th>
                <th>Intentos</th>
                <th>Creado</th>
                <th>Próximo intento</th>
                <th>Acciones</th>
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
                        {requeueing ? 'Reintentando...' : 'Poner en cola'}
                      </button>
                      <button
                        className="button button-ghost button-small"
                        type="button"
                        onClick={() => void onRequeueAndDispatchItem(item.event_id, actor, reason)}
                        disabled={requeueDispatching}
                      >
                        {requeueDispatching ? 'Reintentando...' : 'Reintentar'}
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
        <article className="detail-box" aria-label="Detalle del envío">
          <h3>Detalle {detail.event_id}</h3>
          <p className="muted-text">
            Tamaño: {detail.payload_size} bytes {detail.payload_truncated ? '(truncado)' : ''}
          </p>
          <pre className="payload-preview">{detail.payload_preview}</pre>
        </article>
      )}
    </section>
  )
}
