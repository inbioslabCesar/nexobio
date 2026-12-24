import { useEffect, useState } from 'react'

import { env } from '@/core/config/env'
import { ActiveAlertsPanel } from '@/modules/lis-ops/presentation/components/ActiveAlertsPanel'
import { DeadLetterPanel } from '@/modules/lis-ops/presentation/components/DeadLetterPanel'
import { DispatchMetricsPanel } from '@/modules/lis-ops/presentation/components/DispatchMetricsPanel'
import { GatewayOverview } from '@/modules/lis-ops/presentation/components/GatewayOverview'
import { OperationsStatusBar } from '@/modules/lis-ops/presentation/components/OperationsStatusBar'
import { OutboxAuditPanel } from '@/modules/lis-ops/presentation/components/OutboxAuditPanel'
import { RecentMessagesPanel } from '@/modules/lis-ops/presentation/components/RecentMessagesPanel'
import { useLisOperationsController } from '@/modules/lis-ops/presentation/hooks/useLisOperationsController'

export function LisOperationsPage() {
  const {
    health,
    metrics,
    activeAlerts,
    messageTraces,
    selectedMessageDetail,
    deadLetterItems,
    selectedDeadLetterDetail,
    outboxAuditActions,
    lastDispatchResult,
    lastRequeueResult,
    lastBatchRequeueResult,
    lastUpdatedAt,
    loading,
    dispatching,
    requeueing,
    batchRequeueing,
    requeueDispatching,
    batchRequeueDispatching,
    loadingDeadLetterDetail,
    loadingMessageDetail,
    includeSuppressedAlerts,
    error,
    setIncludeSuppressedAlerts,
    refresh,
    dispatchOutbox,
    loadMessageDetail,
    clearMessageDetail,
    loadDeadLetterDetail,
    requeueDeadLetter,
    requeueDeadLetterBatch,
    requeueDeadLetterAndDispatch,
    requeueDeadLetterBatchAndDispatch,
  } = useLisOperationsController()
  const [autoRefreshEnabled, setAutoRefreshEnabled] = useState(true)
  const [autoRefreshSeconds, setAutoRefreshSeconds] = useState(15)

  useEffect(() => {
    void refresh()
  }, [refresh])

  useEffect(() => {
    if (!autoRefreshEnabled) {
      return
    }

    const intervalMs = Math.max(5, autoRefreshSeconds) * 1000
    const intervalId = window.setInterval(() => {
      void refresh()
    }, intervalMs)

    return () => {
      window.clearInterval(intervalId)
    }
  }, [autoRefreshEnabled, autoRefreshSeconds, refresh])

  return (
    <main className="ops-shell">
      <header className="ops-hero">
        <div>
          <p className="kicker">NEXOBIO LIS HUB</p>
          <h1>Centro de operaciones backend</h1>
          <p>
            Vista inicial para iniciar el frontend con foco operacional: salud del gateway, dispatch y
            control de dead-letter.
          </p>
        </div>
        <div className="hero-actions">
          <button className="button button-ghost" type="button" onClick={() => void refresh()} disabled={loading}>
            {loading ? 'Refrescando...' : 'Refrescar panel'}
          </button>
          <small className="muted-text">API: {env.apiUrl}</small>
        </div>
      </header>

      {error && <p className="error-banner">{error}</p>}

      <OperationsStatusBar
        health={health}
        metrics={metrics}
        activeAlerts={activeAlerts}
        loading={loading}
        autoRefreshEnabled={autoRefreshEnabled}
        autoRefreshSeconds={autoRefreshSeconds}
        onAutoRefreshEnabledChange={setAutoRefreshEnabled}
        onAutoRefreshSecondsChange={setAutoRefreshSeconds}
      />

      <section className="ops-grid">
        <GatewayOverview health={health} lastUpdatedAt={lastUpdatedAt} loading={loading} />
        <DispatchMetricsPanel
          metrics={metrics}
          lastDispatchResult={lastDispatchResult}
          dispatching={dispatching}
          onDispatch={dispatchOutbox}
        />
      </section>

      <ActiveAlertsPanel
        items={activeAlerts}
        includeSuppressed={includeSuppressedAlerts}
        onIncludeSuppressedChange={setIncludeSuppressedAlerts}
      />

      <RecentMessagesPanel
        items={messageTraces}
        detail={selectedMessageDetail}
        loadingDetail={loadingMessageDetail}
        onOpenDetail={loadMessageDetail}
        onCloseDetail={clearMessageDetail}
      />

      {(lastRequeueResult || lastBatchRequeueResult) && (
        <p className="muted-text">
          {lastRequeueResult ? `Requeue item: ${lastRequeueResult.event_id}` : ''}
          {lastRequeueResult && lastBatchRequeueResult ? ' | ' : ''}
          {lastBatchRequeueResult
            ? `Requeue batch: ${lastBatchRequeueResult.requeued} reencolados (limit ${lastBatchRequeueResult.limit})`
            : ''}
        </p>
      )}

      <DeadLetterPanel
        items={deadLetterItems}
        detail={selectedDeadLetterDetail}
        loadingDetail={loadingDeadLetterDetail}
        requeueing={requeueing}
        batchRequeueing={batchRequeueing}
        requeueDispatching={requeueDispatching}
        batchRequeueDispatching={batchRequeueDispatching}
        onLoadDetail={loadDeadLetterDetail}
        onRequeueItem={requeueDeadLetter}
        onRequeueBatch={requeueDeadLetterBatch}
        onRequeueAndDispatchItem={requeueDeadLetterAndDispatch}
        onRequeueAndDispatchBatch={requeueDeadLetterBatchAndDispatch}
      />

      <OutboxAuditPanel items={outboxAuditActions} />
    </main>
  )
}
