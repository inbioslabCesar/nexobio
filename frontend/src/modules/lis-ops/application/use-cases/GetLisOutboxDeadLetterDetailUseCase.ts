import type { OutboxDeadLetterDetail } from '@/modules/lis-ops/domain/entities/OutboxDeadLetterDetail'
import type { LisOperationsRepository } from '@/modules/lis-ops/domain/repositories/LisOperationsRepository'

export class GetLisOutboxDeadLetterDetailUseCase {
  private readonly repository: LisOperationsRepository

  constructor(repository: LisOperationsRepository) {
    this.repository = repository
  }

  async execute(eventId: string, payloadMaxChars = 2000): Promise<OutboxDeadLetterDetail> {
    return this.repository.getDeadLetterDetail(eventId, payloadMaxChars)
  }
}
