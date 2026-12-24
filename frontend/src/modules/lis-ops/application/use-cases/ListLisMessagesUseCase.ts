import type { LisMessageTrace } from '@/modules/lis-ops/domain/entities/LisMessageTrace'
import type { LisOperationsRepository } from '@/modules/lis-ops/domain/repositories/LisOperationsRepository'

export class ListLisMessagesUseCase {
  private readonly repository: LisOperationsRepository

  constructor(repository: LisOperationsRepository) {
    this.repository = repository
  }

  async execute(limit = 40): Promise<LisMessageTrace[]> {
    return this.repository.listMessages(limit)
  }
}
