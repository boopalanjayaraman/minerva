export interface ConversationTurn {
  role: 'user' | 'assistant'
  content: string
  timestamp: string
  type: 'transcript' | 'gemini_response' | 'tool_call' | 'tool_result'
}

export interface Attachment {
  attachment_id: string
  gcs_url: string
  captured_at: string
  source: 'hardware' | 'web'
}

export interface SessionSummary {
  soap_note: string
  recommended_actions: string[]
  gemini_reasoning: string
  generated_at: string
}

export interface Session {
  session_id: string
  user_id: string
  user_email: string
  status: 'active' | 'completed' | 'deleted'
  title: string | null
  created_at: string
  ended_at: string | null
  conversation: ConversationTurn[]
  attachments: Attachment[]
  summary: SessionSummary | null
  ehr_sync_status: 'pending' | 'success' | 'failed'
  ehr_id?: string | null
}

export interface SOAPParsed {
  subjective: string
  objective: string
  assessment: string
  plan: string
}

export function parseSOAPNote(raw: string): SOAPParsed {
  const sections: SOAPParsed = { subjective: '', objective: '', assessment: '', plan: '' }
  const patterns = [
    { key: 'subjective' as const, regex: /Subjective[:\s]+([\s\S]*?)(?=Objective|$)/i },
    { key: 'objective' as const, regex: /Objective[:\s]+([\s\S]*?)(?=Assessment|$)/i },
    { key: 'assessment' as const, regex: /Assessment[:\s]+([\s\S]*?)(?=Plan|$)/i },
    { key: 'plan' as const, regex: /Plan[:\s]+([\s\S]*?)$/i },
  ]
  for (const { key, regex } of patterns) {
    const match = raw.match(regex)
    if (match) sections[key] = match[1].trim()
  }
  if (!sections.subjective && !sections.objective) sections.subjective = raw
  return sections
}
