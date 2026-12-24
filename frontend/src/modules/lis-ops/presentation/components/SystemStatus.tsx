import type { LisEquipment } from '@/modules/lis-ops/domain/entities/LisEquipment'
import type { LisGatewayHealth } from '@/modules/lis-ops/domain/entities/LisGatewayHealth'
import { equipmentName, timeAgo } from '@/modules/lis-ops/presentation/format/labels'

type Props = {
  health: LisGatewayHealth | null
  unreachable: boolean
  equipment: LisEquipment[]
}

type Status = { tone: 'good' | 'warn' | 'bad'; title: string; hint: string }

function resolveStatus(health: LisGatewayHealth | null, unreachable: boolean): Status {
  if (!health) {
    return unreachable
      ? { tone: 'bad', title: 'NexoBio no responde', hint: 'Revisa que el programa esté encendido o avisa a soporte.' }
      : { tone: 'warn', title: 'Comprobando…', hint: '' }
  }
  if (!health.mllp_running) {
    return { tone: 'bad', title: 'Los equipos no pueden enviar resultados', hint: 'Avisa a soporte.' }
  }
  if (health.outbox_dead_letter > 0) {
    return {
      tone: 'warn',
      title: `${health.outbox_dead_letter} resultado(s) no se pudieron enviar`,
      hint: 'Búscalos en la lista y pulsa Reintentar.',
    }
  }
  if (health.delivery_blocked > 0) {
    return {
      tone: 'warn',
      title: 'No se puede enviar al sistema del laboratorio',
      hint: 'Los resultados están guardados y se enviarán solos. Si no pasa en unos minutos, avisa a soporte.',
    }
  }
  if (!health.delivery_enabled) {
    return { tone: 'warn', title: 'Recibiendo resultados', hint: 'El envío al sistema del laboratorio no está configurado.' }
  }
  return { tone: 'good', title: 'Todo funciona', hint: 'Recibiendo y enviando resultados.' }
}

export function SystemStatus({ health, unreachable, equipment }: Props) {
  const status = resolveStatus(health, unreachable)

  return (
    <section className={`system-status system-status-${status.tone}`} aria-live="polite">
      <div>
        <strong>{status.title}</strong>
        {status.hint && <p>{status.hint}</p>}
      </div>
      <ul>
        {equipment.map((item) => (
          <li key={item.equipment_id}>
            {equipmentName(item.profile_id)}: último resultado {timeAgo(item.last_seen_at)}
          </li>
        ))}
      </ul>
    </section>
  )
}
