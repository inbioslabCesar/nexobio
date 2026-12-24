import type { LisGatewayMetrics } from '@/modules/lis-ops/domain/entities/LisGatewayMetrics'
import type { LisOperationsRepository } from '@/modules/lis-ops/domain/repositories/LisOperationsRepository'

export class GetLisGatewayMetricsUseCase {
  private readonly repository: LisOperationsRepository

  constructor(repository: LisOperationsRepository) {
    this.repository = repository
  }

  async execute(): Promise<LisGatewayMetrics> {
    return this.repository.getMetrics()
  }
}
