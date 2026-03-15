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
  multimodal_insights?: string
  gemini_reasoning: string
  generated_at: string
}

export interface Session {
  session_id: string
  session_type?: 'clinical' | 'quick_consult'
  patient_id?: number | null
  user_id: string
  user_email: string
  source?: 'hardware' | 'web'
  status: 'active' | 'completed' | 'deleted'
  title: string | null
  created_at: string
  ended_at: string | null
  conversation: ConversationTurn[]
  attachments: Attachment[]
  attachment_count?: number
  summary: SessionSummary | null
  quick_summary?: string | null
  quick_summary_generated_at?: string | null
  ehr_sync_status: 'pending' | 'success' | 'failed' | 'not_applicable'
  ehr_id?: string | null
  ehr_composition_id?: string | null
  ehr_synced_at?: string | null
  ehr_agent_reasoning?: string | null
  ehr_request_payload?: Record<string, string> | null
  ehr_error?: string | null
  recording_url?: string | null
}

export interface SOAPParsed {
  subjective: string
  objective: string
  assessment: string
  plan: string
}

export function parseSOAPNote(raw: unknown): SOAPParsed {
  // Gemini may return soap_note as an object with SOAP sub-keys instead of a plain string.
  if (raw !== null && typeof raw === 'object') {
    const obj = raw as Record<string, unknown>
    return {
      subjective: String(obj.subjective ?? obj.Subjective ?? ''),
      objective: String(obj.objective ?? obj.Objective ?? ''),
      assessment: String(obj.assessment ?? obj.Assessment ?? ''),
      plan: String(obj.plan ?? obj.Plan ?? ''),
    }
  }
  const str = typeof raw === 'string' ? raw : String(raw ?? '')
  const sections: SOAPParsed = { subjective: '', objective: '', assessment: '', plan: '' }
  const patterns = [
    { key: 'subjective' as const, regex: /Subjective[:\s]+([\s\S]*?)(?=Objective|$)/i },
    { key: 'objective' as const, regex: /Objective[:\s]+([\s\S]*?)(?=Assessment|$)/i },
    { key: 'assessment' as const, regex: /Assessment[:\s]+([\s\S]*?)(?=Plan|$)/i },
    { key: 'plan' as const, regex: /Plan[:\s]+([\s\S]*?)$/i },
  ]
  for (const { key, regex } of patterns) {
    const match = str.match(regex)
    if (match) sections[key] = match[1].trim()
  }
  if (!sections.subjective && !sections.objective) sections.subjective = str
  return sections
}
