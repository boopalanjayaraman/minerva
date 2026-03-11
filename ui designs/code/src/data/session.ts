
        
export interface TranscriptEntry {
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
}

export interface SOAPNote {
  subjective: string;
  objective: string;
  assessment: string;
  plan: string;
}

export interface Attachment {
  id: string;
  url: string;
  timestamp: string;
  description: string;
}

export interface ClinicalSession {
  id: string;
  title: string;
  startTime: string;
  status: 'active' | 'completed';
  transcript: TranscriptEntry[];
  summary?: SOAPNote;
  reasoning?: string;
  attachments: Attachment[];
}

export const MOCK_SESSIONS: ClinicalSession[] = [
  {
    id: "sn-7421",
    title: "Emergency Room Triage - Respiratory Distress",
    startTime: "2026-03-11T10:30:00Z",
    status: "completed",
    transcript: [
      { role: "user", content: "Patient presents with shortness of breath and wheezing.", timestamp: "10:30:15" },
      { role: "assistant", content: "Noted. Initiating respiratory triage protocol. Please capture a photo of the pulse oximetry reading.", timestamp: "10:30:22" },
      { role: "user", content: "SPO2 is 92 on room air. Heart rate 110.", timestamp: "10:31:05" }
    ],
    summary: {
      subjective: "Patient reports sudden onset of breathlessness. History of asthma.",
      objective: "Wheezing heard on auscultation. SPO2: 92%. HR: 110bpm. RR: 24/min.",
      assessment: "Acute exacerbation of asthma. Moderate respiratory distress.",
      plan: "Administer nebulized salbutamol 5mg. Monitor vitals every 15 minutes. Supplemental O2 if SPO2 drops below 90%."
    },
    reasoning: "The patient's clinical presentation and vitals align with moderate asthma exacerbation. The triage priority is categorized as Level 2 (Emergent).",
    attachments: [
      {
        id: "att-001",
        url: "https://spark-builder.s3.us-east-1.amazonaws.com/image/2026/3/11/0a2d01e7-a034-4d44-a0a3-44451322dfbf.png",
        timestamp: "10:31:10",
        description: "Initial SPO2 Measurement"
      },
      {
        id: "att-002",
        url: "https://spark-builder.s3.us-east-1.amazonaws.com/image/2026/3/11/7f98ec49-d3bb-4916-b303-930637ade4d4.png",
        timestamp: "10:32:45",
        description: "Cardiac Monitor"
      }
    ]
  },
  {
    id: "sn-8219",
    title: "Orthopedic Post-Op Checkup",
    startTime: "2026-03-11T09:15:00Z",
    status: "completed",
    transcript: [],
    attachments: [
       {
        id: "att-003",
        url: "https://spark-builder.s3.us-east-1.amazonaws.com/image/2026/3/11/2d8dd68a-2210-4c76-8ad4-96ece3ed437e.png",
        timestamp: "09:18:20",
        description: "Post-op Incision Site"
      }
    ]
  }
];

export const getSessionById = (id: string) => MOCK_SESSIONS.find(s => s.id === id);
        
      