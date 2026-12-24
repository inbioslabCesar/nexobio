import type { LisMessageDetail } from '@/modules/lis-ops/domain/entities/LisMessageDetail'
import type { LisOperationsRepository } from '@/modules/lis-ops/domain/repositories/LisOperationsRepository'

export class GetLisMessageDetailUseCase {
  private readonly repository: LisOperationsRepository

  constructor(repository: LisOperationsRepository) {
    this.repository = repository
  }

  async execute(recordId: string, payloadMaxChars = 12000): Promise<LisMessageDetail> {
    const cleanRecordId = recordId.trim()
    if (!cleanRecordId) {
      throw new Error('record_id es obligatorio')
    }

    return this.repository.getMessageDetail(cleanRecordId, payloadMaxChars)
  }
}
