import api from './api'
import type { Attachment } from '@/types/session'

export const attachmentService = {
  async uploadPhoto(sessionId: string, blob: Blob): Promise<{ attachment_id: string; gcs_url: string; captured_at: string }> {
    const form = new FormData()
    form.append('file', blob, 'capture.jpg')
    form.append('source', 'web')
    const { data } = await api.post(`/api/sessions/${sessionId}/attach`, form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    return data
  },
  async getAttachments(sessionId: string): Promise<Attachment[]> {
    const { data } = await api.get(`/api/sessions/${sessionId}/attachments`)
    return data
  },
}
