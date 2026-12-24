import { useCallback, useMemo, useRef, useState } from 'react'

import { HttpClient } from '@/core/http/httpClient'
import { DispatchLisOutboxUseCase } from '@/modules/lis-ops/application/use-cases/DispatchLisOutboxUseCase'
import { GetLisGatewayHealthUseCase } from '@/modules/lis-ops/application/use-cases/GetLisGatewayHealthUseCase'
import { GetLisGatewayMetricsUseCase } from '@/modules/lis-ops/application/use-cases/GetLisGatewayMetricsUseCase'
import { GetLisMessageDetailUseCase } from '@/modules/lis-ops/application/use-cases/GetLisMessageDetailUseCase'
import { GetLisOutboxDeadLetterDetailUseCase } from '@/modules/lis-ops/application/use-cases/GetLisOutboxDeadLetterDetailUseCase'
import { ListLisEquipmentUseCase } from '@/modules/lis-ops/application/use-cases/ListLisEquipmentUseCase'
import { ListLisActiveAlertsUseCase } from '@/modules/lis-ops/application/use-cases/ListLisActiveAlertsUseCase'
import { ListLisMessagesUseCase } from '@/modules/lis-ops/application/use-cases/ListLisMessagesUseCase'
import { ListLisOutboxAuditUseCase } from '@/modules/lis-ops/application/use-cases/ListLisOutboxAuditUseCase'
import { ListLisOutboxDeadLetterUseCase } from '@/modules/lis-ops/application/use-cases/ListLisOutboxDeadLetterUseCase'
import { RequeueLisOutboxDeadLetterBatchUseCase } from '@/modules/lis-ops/application/use-cases/RequeueLisOutboxDeadLetterBatchUseCase'
import { RequeueLisOutboxDeadLetterUseCase } from '@/modules/lis-ops/application/use-cases/RequeueLisOutboxDeadLetterUseCase'
import type { DispatchOutboxResult } from '@/modules/lis-ops/domain/entities/DispatchOutboxResult'
import type { LisEquipment } from '@/modules/lis-ops/domain/entities/LisEquipment'
import type { LisActiveAlert } from '@/modules/lis-ops/domain/entities/LisActiveAlert'
import type { LisGatewayHealth } from '@/modules/lis-ops/domain/entities/LisGatewayHealth'
import type { LisGatewayMetrics } from '@/modules/lis-ops/domain/entities/LisGatewayMetrics'
import type { LisMessageDetail } from '@/modules/lis-ops/domain/entities/LisMessageDetail'
import type { LisMessageTrace } from '@/modules/lis-ops/domain/entities/LisMessageTrace'
import type { OutboxAuditAction } from '@/modules/lis-ops/domain/entities/OutboxAuditAction'
import type { OutboxDeadLetterDetail } from '@/modules/lis-ops/domain/entities/OutboxDeadLetterDetail'
import type { OutboxDeadLetterItem } from '@/modules/lis-ops/domain/entities/OutboxDeadLetterItem'
import type { RequeueDeadLetterBatchResult } from '@/modules/lis-ops/domain/entities/RequeueDeadLetterBatchResult'
import type { RequeueDeadLetterResult } from '@/modules/lis-ops/domain/entities/RequeueDeadLetterResult'
import { HttpLisOperationsRepository } from '@/modules/lis-ops/infrastructure/repositories/HttpLisOperationsRepository'

// The full list is heavy, so it is only reloaded when the light check shows a change.
const FULL_REFRESH_RESULTS_MS = 30_000
const FULL_REFRESH_SUPPORT_MS = 10_000

function changeSignature(health: LisGatewayHealth): string {
  return [health.messages_count, health.outbox_pending, health.delivery_blocked, health.outbox_dead_letter].join('|')
}

const DEAD_LETTER_LIST_LIMIT = 25
const AUDIT_LIST_LIMIT = 25
const ACTIVE_ALERTS_LIMIT = 30
const MESSAGES_LIST_LIMIT = 60
const MESSAGE_DETAIL_PAYLOAD_MAX_CHARS = 12000
const PAYLOAD_PREVIEW_MAX_CHARS = 3000

export function useLisOperationsController() {
  const [health, setHealth] = useState<LisGatewayHealth | null>(null)
  const [equipment, setEquipment] = useState<LisEquipment[]>([])
  const [metrics, setMetrics] = useState<LisGatewayMetrics | null>(null)
  const [activeAlerts, setActiveAlerts] = useState<LisActiveAlert[]>([])
  const [messageTraces, setMessageTraces] = useState<LisMessageTrace[]>([])
  const [selectedMessageDetail, setSelectedMessageDetail] = useState<LisMessageDetail | null>(null)
  const [deadLetterItems, setDeadLetterItems] = useState<OutboxDeadLetterItem[]>([])
  const [selectedDeadLetterDetail, setSelectedDeadLetterDetail] = useState<OutboxDeadLetterDetail | null>(null)
  const [outboxAuditActions, setOutboxAuditActions] = useState<OutboxAuditAction[]>([])
  const [lastDispatchResult, setLastDispatchResult] = useState<DispatchOutboxResult | null>(null)
  const [lastRequeueResult, setLastRequeueResult] = useState<RequeueDeadLetterResult | null>(null)
  const [lastBatchRequeueResult, setLastBatchRequeueResult] =
    useState<RequeueDeadLetterBatchResult | null>(null)
  const [lastUpdatedAt, setLastUpdatedAt] = useState<Date | null>(null)
  const [loading, setLoading] = useState(false)
  const [dispatching, setDispatching] = useState(false)
  const [requeueing, setRequeueing] = useState(false)
  const [batchRequeueing, setBatchRequeueing] = useState(false)
  const [requeueDispatching, setRequeueDispatching] = useState(false)
  const [batchRequeueDispatching, setBatchRequeueDispatching] = useState(false)
  const [loadingDeadLetterDetail, setLoadingDeadLetterDetail] = useState(false)
  const [loadingMessageDetail, setLoadingMessageDetail] = useState(false)
  const [includeSuppressedAlerts, setIncludeSuppressedAlerts] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const dependencies = useMemo(() => {
    const repository = new HttpLisOperationsRepository(new HttpClient())
    return {
      getHealthUseCase: new GetLisGatewayHealthUseCase(repository),
      listEquipmentUseCase: new ListLisEquipmentUseCase(repository),
      getMetricsUseCase: new GetLisGatewayMetricsUseCase(repository),
      getMessageDetailUseCase: new GetLisMessageDetailUseCase(repository),
      listActiveAlertsUseCase: new ListLisActiveAlertsUseCase(repository),
      listMessagesUseCase: new ListLisMessagesUseCase(repository),
      listDeadLetterUseCase: new ListLisOutboxDeadLetterUseCase(repository),
      getDeadLetterDetailUseCase: new GetLisOutboxDeadLetterDetailUseCase(repository),
      listOutboxAuditUseCase: new ListLisOutboxAuditUseCase(repository),
      dispatchOutboxUseCase: new DispatchLisOutboxUseCase(repository),
      requeueDeadLetterUseCase: new RequeueLisOutboxDeadLetterUseCase(repository),
      requeueDeadLetterBatchUseCase: new RequeueLisOutboxDeadLetterBatchUseCase(repository),
    }
  }, [])

  const supportVisibleRef = useRef(false)
  const signatureRef = useRef('')
  const waitingRef = useRef(false)
  const fullRefreshAtRef = useRef(0)
  const pollingRef = useRef(false)

  const refresh = useCallback(async () => {
    setLoading(true)
    setError(null)

    try {
      const [nextHealth, nextMessages, nextEquipment] = await Promise.all([
        dependencies.getHealthUseCase.execute(),
        dependencies.listMessagesUseCase.execute(MESSAGES_LIST_LIMIT),
        dependencies.listEquipmentUseCase.execute(),
      ])

      setHealth(nextHealth)
      setMessageTraces(nextMessages)
      setEquipment(nextEquipment)
      setLastUpdatedAt(new Date())
      signatureRef.current = changeSignature(nextHealth)
      waitingRef.current = nextMessages.some((item) => item.delivery === 'waiting')
      fullRefreshAtRef.current = Date.now()

      // Support data loads afterwards: the alert server can take seconds to answer.
      if (supportVisibleRef.current) {
        const [nextMetrics, nextAlerts, nextDeadLetter, nextAuditActions] = await Promise.all([
          dependencies.getMetricsUseCase.execute(),
          dependencies.listActiveAlertsUseCase.execute(ACTIVE_ALERTS_LIMIT, includeSuppressedAlerts),
          dependencies.listDeadLetterUseCase.execute(DEAD_LETTER_LIST_LIMIT),
          dependencies.listOutboxAuditUseCase.execute(AUDIT_LIST_LIMIT),
        ])
        setMetrics(nextMetrics)
        setActiveAlerts(nextAlerts)
        setDeadLetterItems(nextDeadLetter)
        setOutboxAuditActions(nextAuditActions)
      }
    } catch (err) {
      setHealth(null)
      signatureRef.current = ''
      setError(err instanceof Error ? err.message : 'No se pudo refrescar el estado del gateway')
    } finally {
      setLoading(false)
    }
  }, [dependencies, includeSuppressedAlerts])

  const poll = useCallback(async () => {
    if (pollingRef.current) return
    pollingRef.current = true

    try {
      const nextHealth = await dependencies.getHealthUseCase.execute()
      const fullEveryMs = supportVisibleRef.current ? FULL_REFRESH_SUPPORT_MS : FULL_REFRESH_RESULTS_MS
      const changed =
        changeSignature(nextHealth) !== signatureRef.current ||
        (waitingRef.current && nextHealth.delivery_blocked === 0) ||
        Date.now() - fullRefreshAtRef.current >= fullEveryMs
      setHealth(nextHealth)
      if (changed) await refresh()
    } catch (err) {
      setHealth(null)
      signatureRef.current = ''
      setError(err instanceof Error ? err.message : 'No se pudo consultar el estado del gateway')
    } finally {
      pollingRef.current = false
    }
  }, [dependencies, refresh])

  const setSupportVisible = useCallback((visible: boolean) => {
    supportVisibleRef.current = visible
  }, [])

  const dispatchOutbox = useCallback(async () => {
    setDispatching(true)
    setError(null)

    try {
      const result = await dependencies.dispatchOutboxUseCase.execute()
      setLastDispatchResult(result)
      await refresh()
      return true
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo disparar el outbox manual')
      return false
    } finally {
      setDispatching(false)
    }
  }, [dependencies, refresh])

  const loadMessageDetail = useCallback(
    async (recordId: string) => {
      setLoadingMessageDetail(true)
      setError(null)

      try {
        const detail = await dependencies.getMessageDetailUseCase.execute(
          recordId,
          MESSAGE_DETAIL_PAYLOAD_MAX_CHARS,
        )
        setSelectedMessageDetail(detail)
      } catch (err) {
        setError(err instanceof Error ? err.message : 'No se pudo cargar detalle de mensaje')
      } finally {
        setLoadingMessageDetail(false)
      }
    },
    [dependencies],
  )

  const clearMessageDetail = useCallback(() => {
    setSelectedMessageDetail(null)
  }, [])

  const loadDeadLetterDetail = useCallback(
    async (eventId: string) => {
      setLoadingDeadLetterDetail(true)
      setError(null)

      try {
        const detail = await dependencies.getDeadLetterDetailUseCase.execute(
          eventId,
          PAYLOAD_PREVIEW_MAX_CHARS,
        )
        setSelectedDeadLetterDetail(detail)
      } catch (err) {
        setError(err instanceof Error ? err.message : 'No se pudo cargar detalle dead-letter')
      } finally {
        setLoadingDeadLetterDetail(false)
      }
    },
    [dependencies],
  )

  const requeueDeadLetter = useCallback(
    async (eventId: string, actor: string, reason?: string) => {
      setRequeueing(true)
      setError(null)

      try {
        const result = await dependencies.requeueDeadLetterUseCase.execute(eventId, actor, reason)
        setLastRequeueResult(result)
        setSelectedDeadLetterDetail(null)
        await refresh()
        return true
      } catch (err) {
        setError(err instanceof Error ? err.message : 'No se pudo reencolar evento')
        return false
      } finally {
        setRequeueing(false)
      }
    },
    [dependencies, refresh],
  )

  const requeueDeadLetterBatch = useCallback(
    async (profileId: string | null, limit: number, actor: string, reason?: string) => {
      setBatchRequeueing(true)
      setError(null)

      try {
        const result = await dependencies.requeueDeadLetterBatchUseCase.execute(
          profileId,
          limit,
          actor,
          reason,
        )
        setLastBatchRequeueResult(result)
        await refresh()
        return true
      } catch (err) {
        setError(err instanceof Error ? err.message : 'No se pudo reencolar por lote')
        return false
      } finally {
        setBatchRequeueing(false)
      }
    },
    [dependencies, refresh],
  )

  const requeueDeadLetterAndDispatch = useCallback(
    async (eventId: string, actor: string, reason?: string) => {
      setRequeueDispatching(true)
      setError(null)

      try {
        const requeueResult = await dependencies.requeueDeadLetterUseCase.execute(eventId, actor, reason)
        setLastRequeueResult(requeueResult)
        setSelectedDeadLetterDetail(null)

        const dispatchResult = await dependencies.dispatchOutboxUseCase.execute()
        setLastDispatchResult(dispatchResult)

        await refresh()
        return true
      } catch (err) {
        setError(err instanceof Error ? err.message : 'No se pudo ejecutar requeue + dispatch')
        return false
      } finally {
        setRequeueDispatching(false)
      }
    },
    [dependencies, refresh],
  )

  const requeueDeadLetterBatchAndDispatch = useCallback(
    async (profileId: string | null, limit: number, actor: string, reason?: string) => {
      setBatchRequeueDispatching(true)
      setError(null)

      try {
        const batchResult = await dependencies.requeueDeadLetterBatchUseCase.execute(
          profileId,
          limit,
          actor,
          reason,
        )
        setLastBatchRequeueResult(batchResult)

        const dispatchResult = await dependencies.dispatchOutboxUseCase.execute()
        setLastDispatchResult(dispatchResult)

        await refresh()
        return true
      } catch (err) {
        setError(err instanceof Error ? err.message : 'No se pudo ejecutar requeue por lote + dispatch')
        return false
      } finally {
        setBatchRequeueDispatching(false)
      }
    },
    [dependencies, refresh],
  )

  return {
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
  }
}
