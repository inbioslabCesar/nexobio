import { useEffect, useState } from 'react'

import { env } from '@/core/config/env'
import { ActiveAlertsPanel } from '@/modules/lis-ops/presentation/components/ActiveAlertsPanel'
import { DeadLetterPanel } from '@/modules/lis-ops/presentation/components/DeadLetterPanel'
import { DispatchMetricsPanel } from '@/modules/lis-ops/presentation/components/DispatchMetricsPanel'
import { GatewayOverview } from '@/modules/lis-ops/presentation/components/GatewayOverview'
import { OutboxAuditPanel } from '@/modules/lis-ops/presentation/components/OutboxAuditPanel'
import { RecentMessagesPanel } from '@/modules/lis-ops/presentation/components/RecentMessagesPanel'
import { ResultsPanel } from '@/modules/lis-ops/presentation/components/ResultsPanel'
import { SystemStatus } from '@/modules/lis-ops/presentation/components/SystemStatus'
import { useLisOperationsController } from '@/modules/lis-ops/presentation/hooks/useLisOperationsController'

const POLL_MS = 2_000

export function LisOperationsPage() {
  const {
    health,
    equipment,
    metrics,
    activeAlerts,
    messageTraces,
    selectedMessageDetail,
    deadLetterItems,
    selectedDeadLetterDetail,
    outboxAuditActions,
    lastDispatchResult,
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
    poll,
    setSupportVisible,
    dispatchOutbox,
    loadMessageDetail,
    clearMessageDetail,
    loadDeadLetterDetail,
    requeueDeadLetter,
    requeueDeadLetterBatch,
    requeueDeadLetterAndDispatch,
    requeueDeadLetterBatchAndDispatch,
  } = useLisOperationsController()
  const [tab, setTab] = useState<'results' | 'support'>('results')

  useEffect(() => {
    setSupportVisible(tab === 'support')
    void refresh()
    const intervalId = window.setInterval(() => void poll(), POLL_MS)
    return () => window.clearInterval(intervalId)
  }, [tab, refresh, poll, setSupportVisible])

  const changeTab = (next: 'results' | 'support') => {
    clearMessageDetail()
    setTab(next)
  }

  return (
    <main className="ops-shell">
      <header className="app-header">
        <h1>NexoBio</h1>
        <nav className="tabs">
          <button
            type="button"
            className={`button ${tab === 'results' ? 'button-primary' : 'button-ghost'}`}
            onClick={() => changeTab('results')}
          >
            Resultados
          </button>
          <button
            type="button"
            className={`button ${tab === 'support' ? 'button-primary' : 'button-ghost'}`}
            onClick={() => changeTab('support')}
          >
            Soporte
          </button>
        </nav>
      </header>

      <SystemStatus health={health} unreachable={error !== null} equipment={equipment} />

      {tab === 'results' ? (
        <ResultsPanel
          items={messageTraces}
          detail={selectedMessageDetail}
          retrying={requeueDispatching}
          onOpenDetail={loadMessageDetail}
          onCloseDetail={clearMessageDetail}
          onRetry={(recordId) => void requeueDeadLetterAndDispatch(recordId, 'usuario', 'reintento')}
        />
      ) : (
        <>
          {error && <p className="error-banner">{error}</p>}
          <p className="muted-text">Dirección del servidor: {env.apiUrl}</p>

          <section className="ops-grid">
            <GatewayOverview health={health} lastUpdatedAt={lastUpdatedAt} loading={loading} />
            <DispatchMetricsPanel
              metrics={metrics}
              lastDispatchResult={lastDispatchResult}
              dispatching={dispatching}
              onDispatch={dispatchOutbox}
            />
          </section>

          <RecentMessagesPanel
            items={messageTraces}
            detail={selectedMessageDetail}
            loadingDetail={loadingMessageDetail}
            onOpenDetail={loadMessageDetail}
            onCloseDetail={clearMessageDetail}
          />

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

          <ActiveAlertsPanel
            items={activeAlerts}
            includeSuppressed={includeSuppressedAlerts}
            onIncludeSuppressedChange={setIncludeSuppressedAlerts}
          />

          <OutboxAuditPanel items={outboxAuditActions} />
        </>
      )}
    </main>
  )
}
