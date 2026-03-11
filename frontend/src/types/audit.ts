export interface AuditLogEntry {
  id?: string
  timestamp: string
  user_id: string
  user_email: string
  event_type: string
  details: {
    session_id?: string
    ip_address?: string
    user_agent?: string
    extra?: Record<string, unknown>
  }
}

export interface AuditResponse {
  total: number
  items: AuditLogEntry[]
}
