import type { LisActiveAlert } from '@/modules/lis-ops/domain/entities/LisActiveAlert'
import type { LisGatewayHealth } from '@/modules/lis-ops/domain/entities/LisGatewayHealth'
import type { LisGatewayMetrics } from '@/modules/lis-ops/domain/entities/LisGatewayMetrics'

type Props = {
  health: LisGatewayHealth | null
  metrics: LisGatewayMetrics | null
  activeAlerts: LisActiveAlert[]
  loading: boolean
  autoRefreshEnabled: boolean
  autoRefreshSeconds: number
  onAutoRefreshEnabledChange: (enabled: boolean) => void
  onAutoRefreshSecondsChange: (seconds: number) => void
}

function healthToneClassName(level: 'good' | 'warn' | 'bad'): string {
  if (level === 'good') {
    return 'status-pill status-good'
  }
  if (level === 'warn') {
    return 'status-pill status-warn'
  }
  return 'status-pill status-bad'
}

export function OperationsStatusBar({
  health,
  metrics,
  activeAlerts,
  loading,
  autoRefreshEnabled,
  autoRefreshSeconds,
  onAutoRefreshEnabledChange,
  onAutoRefreshSecondsChange,
}: Props) {
  const criticalAlerts = activeAlerts.filter((item) => item.severity.toLowerCase() === 'critical').length
  const hasDeadLetter = (health?.outbox_dead_letter ?? 0) > 0
  const retryTotal = metrics?.dispatch_retried_total ?? 0

  const overallLevel: 'good' | 'warn' | 'bad' = criticalAlerts > 0 ? 'bad' : hasDeadLetter || retryTotal > 0 ? 'warn' : 'good'

  const overallText =
    overallLevel === 'good'
      ? 'Operacion estable'
      : overallLevel === 'warn'
        ? 'Requiere revision'
        : 'Incidente activo'

  return (
    <section className="status-bar" aria-label="Operational status">
      <div className="status-left">
        <span className={healthToneClassName(overallLevel)}>{overallText}</span>
        <span className="muted-text">
          {loading
            ? 'Actualizando datos...'
            : `Critical ${criticalAlerts} | DLQ ${health?.outbox_dead_letter ?? 0} | Retries ${retryTotal}`}
        </span>
      </div>

      <div className="status-controls">
        <label className="checkbox-row">
          <input
            type="checkbox"
            checked={autoRefreshEnabled}
            onChange={(event) => onAutoRefreshEnabledChange(event.target.checked)}
          />
          Auto-refresh
        </label>

        <label className="inline-input-label">
          cada
          <input
            type="number"
            min={5}
            max={300}
            value={autoRefreshSeconds}
            className="input input-compact"
            onChange={(event) => onAutoRefreshSecondsChange(Number(event.target.value || 10))}
            disabled={!autoRefreshEnabled}
          />
          seg
        </label>
      </div>
    </section>
  )
}
