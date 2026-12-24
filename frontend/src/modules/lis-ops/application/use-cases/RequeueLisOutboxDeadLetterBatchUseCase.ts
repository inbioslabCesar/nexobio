import type { RequeueDeadLetterBatchResult } from '@/modules/lis-ops/domain/entities/RequeueDeadLetterBatchResult'
import type { LisOperationsRepository } from '@/modules/lis-ops/domain/repositories/LisOperationsRepository'

export class RequeueLisOutboxDeadLetterBatchUseCase {
  private readonly repository: LisOperationsRepository

  constructor(repository: LisOperationsRepository) {
    this.repository = repository
  }

  async execute(
    profileId: string | null,
    limit: number,
    actor: string,
    reason?: string,
  ): Promise<RequeueDeadLetterBatchResult> {
    const cleanActor = actor.trim()
    if (!cleanActor) {
      throw new Error('actor es obligatorio para requeue por lote')
    }

    if (limit < 1 || limit > 500) {
      throw new Error('limit debe estar entre 1 y 500')
    }

    const cleanProfileId = profileId?.trim() || null
    return this.repository.requeueDeadLetterBatch(cleanProfileId, limit, cleanActor, reason)
  }
}
