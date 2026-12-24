import type { RequeueDeadLetterResult } from '@/modules/lis-ops/domain/entities/RequeueDeadLetterResult'
import type { LisOperationsRepository } from '@/modules/lis-ops/domain/repositories/LisOperationsRepository'

export class RequeueLisOutboxDeadLetterUseCase {
  private readonly repository: LisOperationsRepository

  constructor(repository: LisOperationsRepository) {
    this.repository = repository
  }

  async execute(eventId: string, actor: string, reason?: string): Promise<RequeueDeadLetterResult> {
    const cleanActor = actor.trim()
    if (!cleanActor) {
      throw new Error('actor es obligatorio para requeue')
    }

    return this.repository.requeueDeadLetter(eventId, cleanActor, reason)
  }
}
