
        
export interface AuditLogEntry {
  id: string;
  timestamp: string;
  user: string;
  eventType: 'VIEW_DASHBOARD' | 'VIEW_SESSION' | 'START_SESSION' | 'CAPTURE_PHOTO' | 'END_SESSION' | 'LOGIN' | 'LOGOUT';
  details: string;
}

export const MOCK_AUDIT_LOGS: AuditLogEntry[] = [
  {
    id: "log-5001",
    timestamp: "2026-03-11T10:45:12Z",
    user: "dr_smith@hospital.org",
    eventType: "END_SESSION",
    details: "Session sn-7421 completed and summarized."
  },
  {
    id: "log-5002",
    timestamp: "2026-03-11T10:31:05Z",
    user: "dr_smith@hospital.org",
    eventType: "CAPTURE_PHOTO",
    details: "Photo attachment att-001 added to session sn-7421."
  },
  {
    id: "log-5003",
    timestamp: "2026-03-11T10:30:00Z",
    user: "dr_smith@hospital.org",
    eventType: "START_SESSION",
    details: "New clinical session sn-7421 started."
  },
  {
    id: "log-5004",
    timestamp: "2026-03-11T09:00:00Z",
    user: "dr_smith@hospital.org",
    eventType: "LOGIN",
    details: "Successful Google Sign-In."
  }
];
        
      