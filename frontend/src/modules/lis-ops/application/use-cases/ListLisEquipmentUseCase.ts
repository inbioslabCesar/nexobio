import type { LisEquipment } from '@/modules/lis-ops/domain/entities/LisEquipment'
import type { LisOperationsRepository } from '@/modules/lis-ops/domain/repositories/LisOperationsRepository'

export class ListLisEquipmentUseCase {
  private readonly repository: LisOperationsRepository

  constructor(repository: LisOperationsRepository) {
    this.repository = repository
  }

  execute(): Promise<LisEquipment[]> {
    return this.repository.listEquipment()
  }
}
