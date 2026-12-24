import type { LisActiveAlert } from '@/modules/lis-ops/domain/entities/LisActiveAlert'
import type { LisOperationsRepository } from '@/modules/lis-ops/domain/repositories/LisOperationsRepository'

export class ListLisActiveAlertsUseCase {
  private readonly repository: LisOperationsRepository

  constructor(repository: LisOperationsRepository) {
    this.repository = repository
  }

  async execute(limit = 20, includeSuppressed = true): Promise<LisActiveAlert[]> {
    return this.repository.listActiveAlerts(limit, includeSuppressed)
  }
}
