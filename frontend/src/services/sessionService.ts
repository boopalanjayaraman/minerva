import api from './api'
import type { Session } from '@/types/session'

export const sessionService = {
  async startSession(sessionType: 'clinical' | 'quick_consult' = 'clinical'): Promise<{ session_id: string; created_at: string }> {
    const { data } = await api.post(`/api/sessions/start?session_type=${sessionType}`)
    return data
  },
  async endSession(sessionId: string): Promise<Session> {
    const { data } = await api.post(`/api/sessions/${sessionId}/end`)
    return data
  },
  async getSessions(params?: { status?: string; limit?: number; skip?: number }): Promise<{ items: Session[]; total: number; active: number; completed: number; total_photos: number }> {
    const { data } = await api.get('/api/sessions', { params })
    return data
  },
  async getSession(sessionId: string): Promise<Session> {
    const { data } = await api.get(`/api/sessions/${sessionId}`)
    return data
  },
  async deleteSession(sessionId: string): Promise<void> {
    await api.delete(`/api/sessions/${sessionId}`)
  },
  async triggerEhrSync(sessionId: string): Promise<void> {
    await api.post(`/api/sessions/${sessionId}/sync`)
  },
}
