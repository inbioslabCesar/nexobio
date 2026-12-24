import type { OutboxAuditAction } from '@/modules/lis-ops/domain/entities/OutboxAuditAction'
import type { LisOperationsRepository } from '@/modules/lis-ops/domain/repositories/LisOperationsRepository'

export class ListLisOutboxAuditUseCase {
  private readonly repository: LisOperationsRepository

  constructor(repository: LisOperationsRepository) {
    this.repository = repository
  }

  async execute(limit = 25): Promise<OutboxAuditAction[]> {
    return this.repository.listOutboxAudit(limit)
  }
}
