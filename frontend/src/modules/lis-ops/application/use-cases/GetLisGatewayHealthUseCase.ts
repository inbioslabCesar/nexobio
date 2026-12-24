import type { LisGatewayHealth } from '@/modules/lis-ops/domain/entities/LisGatewayHealth'
import type { LisOperationsRepository } from '@/modules/lis-ops/domain/repositories/LisOperationsRepository'

export class GetLisGatewayHealthUseCase {
  private readonly repository: LisOperationsRepository

  constructor(repository: LisOperationsRepository) {
    this.repository = repository
  }

  async execute(): Promise<LisGatewayHealth> {
    return this.repository.getHealth()
  }
}
