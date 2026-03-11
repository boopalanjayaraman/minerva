import api from './api'
import type { AuditResponse } from '@/types/audit'

export const auditService = {
  async getAuditLogs(params?: { event_type?: string; from_date?: string; to_date?: string; limit?: number; skip?: number }): Promise<AuditResponse> {
    const { data } = await api.get('/api/audit', { params })
    return data
  },
}
