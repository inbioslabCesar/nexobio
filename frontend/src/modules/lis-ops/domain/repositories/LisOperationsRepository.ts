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

export interface LisOperationsRepository {
  getHealth(): Promise<LisGatewayHealth>
  listEquipment(): Promise<LisEquipment[]>
  getMetrics(): Promise<LisGatewayMetrics>
  listActiveAlerts(limit: number, includeSuppressed: boolean): Promise<LisActiveAlert[]>
  listMessages(limit: number): Promise<LisMessageTrace[]>
  getMessageDetail(recordId: string, payloadMaxChars: number): Promise<LisMessageDetail>
  listDeadLetter(limit: number): Promise<OutboxDeadLetterItem[]>
  getDeadLetterDetail(eventId: string, payloadMaxChars: number): Promise<OutboxDeadLetterDetail>
  requeueDeadLetter(eventId: string, actor: string, reason?: string): Promise<RequeueDeadLetterResult>
  requeueDeadLetterBatch(
    profileId: string | null,
    limit: number,
    actor: string,
    reason?: string,
  ): Promise<RequeueDeadLetterBatchResult>
  listOutboxAudit(limit: number): Promise<OutboxAuditAction[]>
  dispatchOutbox(): Promise<DispatchOutboxResult>
}
