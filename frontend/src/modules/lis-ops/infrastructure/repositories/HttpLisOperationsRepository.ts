import { env } from '@/core/config/env'
import { HttpClient } from '@/core/http/httpClient'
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
import type { LisOperationsRepository } from '@/modules/lis-ops/domain/repositories/LisOperationsRepository'
import type { RequeueDeadLetterBatchResult } from '@/modules/lis-ops/domain/entities/RequeueDeadLetterBatchResult'
import type { RequeueDeadLetterResult } from '@/modules/lis-ops/domain/entities/RequeueDeadLetterResult'

export class HttpLisOperationsRepository implements LisOperationsRepository {
  private readonly httpClient: HttpClient

  constructor(httpClient: HttpClient) {
    this.httpClient = httpClient
  }

  async getHealth(): Promise<LisGatewayHealth> {
    return this.httpClient.get<LisGatewayHealth>('/integrations/lis/health')
  }

  async listEquipment(): Promise<LisEquipment[]> {
    return this.httpClient.get<LisEquipment[]>('/integrations/lis/equipment')
  }

  async getMetrics(): Promise<LisGatewayMetrics> {
    return this.httpClient.get<LisGatewayMetrics>('/integrations/lis/metrics')
  }

  async listActiveAlerts(limit: number, includeSuppressed: boolean): Promise<LisActiveAlert[]> {
    return this.httpClient.get<LisActiveAlert[]>(
      `/integrations/lis/alerts?limit=${limit}&include_suppressed=${includeSuppressed}`,
    )
  }

  async listMessages(limit: number): Promise<LisMessageTrace[]> {
    return this.httpClient.get<LisMessageTrace[]>(`/integrations/lis/messages?limit=${limit}`)
  }

  async getMessageDetail(recordId: string, payloadMaxChars: number): Promise<LisMessageDetail> {
    return this.httpClient.get<LisMessageDetail>(
      `/integrations/lis/messages/${recordId}?payload_max_chars=${payloadMaxChars}`,
    )
  }

  async listDeadLetter(limit: number): Promise<OutboxDeadLetterItem[]> {
    return this.httpClient.get<OutboxDeadLetterItem[]>(
      `/integrations/lis/outbox/dead-letter?limit=${limit}`,
    )
  }

  async getDeadLetterDetail(eventId: string, payloadMaxChars: number): Promise<OutboxDeadLetterDetail> {
    return this.httpClient.get<OutboxDeadLetterDetail>(
      `/integrations/lis/outbox/dead-letter/${eventId}?payload_max_chars=${payloadMaxChars}`,
    )
  }

  async requeueDeadLetter(
    eventId: string,
    actor: string,
    reason?: string,
  ): Promise<RequeueDeadLetterResult> {
    return this.httpClient.post<RequeueDeadLetterResult>(
      `/integrations/lis/outbox/requeue/${eventId}`,
      {
        actor,
        reason: reason?.trim() || null,
      },
      {
        headers: this.opsHeaders(actor),
      },
    )
  }

  async requeueDeadLetterBatch(
    profileId: string | null,
    limit: number,
    actor: string,
    reason?: string,
  ): Promise<RequeueDeadLetterBatchResult> {
    return this.httpClient.post<RequeueDeadLetterBatchResult>(
      '/integrations/lis/outbox/requeue-batch',
      {
        profile_id: profileId,
        limit,
        actor,
        reason: reason?.trim() || null,
      },
      {
        headers: this.opsHeaders(actor),
      },
    )
  }

  async listOutboxAudit(limit: number): Promise<OutboxAuditAction[]> {
    return this.httpClient.get<OutboxAuditAction[]>(`/integrations/lis/outbox/audit?limit=${limit}`)
  }

  async dispatchOutbox(): Promise<DispatchOutboxResult> {
    return this.httpClient.post<DispatchOutboxResult>('/integrations/lis/outbox/dispatch', {})
  }

  private opsHeaders(actor: string): Record<string, string> {
    const headers: Record<string, string> = {
      'X-Ops-Actor': actor,
    }

    if (env.outboxOpsKey) {
      headers['X-Ops-Key'] = env.outboxOpsKey
    }

    if (env.outboxOpsRole) {
      headers['X-Ops-Role'] = env.outboxOpsRole
    }

    return headers
  }
}
