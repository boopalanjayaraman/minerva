import { useState, useEffect, useRef } from 'react'
import { useParams } from 'react-router-dom'
import PageContainer from '@/components/common/PageContainer'
import EmptyState from '@/components/common/EmptyState'
import { Skeleton } from '@/components/ui/skeleton'
import SafeIcon from '@/components/common/SafeIcon'
import SessionDetailHeader from './SessionDetailHeader'
import TranscriptPanel from './TranscriptPanel'
import PhotoGallery from './PhotoGallery'
import SOAPNoteSection from './SOAPNoteSection'
import ReasoningSection from './ReasoningSection'
import EHRSyncSection from './EHRSyncSection'
import ActionsSection from './ActionsSection'
import { sessionService } from '@/services/sessionService'
import type { Session } from '@/types/session'

const POLL_INTERVAL_MS = 5000
const POLL_MAX_ATTEMPTS = 24 // 2 minutes

export default function SessionDetailContent() {
  const { sessionId } = useParams<{ sessionId: string }>()
  const [session, setSession] = useState<Session | null>(null)
  const [loading, setLoading] = useState(true)
  const [notFound, setNotFound] = useState(false)
  const pollCountRef = useRef(0)
  const pollTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  // Poll until summary is set. The backend writes recording_url to DB *before*
  // running the summarizer, so by the time summary appears, recording_url is
  // already stored (or null because no camera frames were captured).
  const isQuickConsult = (s: Session) => s.session_type === 'quick_consult'
  const isProcessing = (s: Session) =>
    s.status === 'completed' && (isQuickConsult(s) ? !s.quick_summary : !s.summary)

  useEffect(() => {
    if (!sessionId) return

    const fetchSession = async (isInitial = false) => {
      try {
        const data = await sessionService.getSession(sessionId)
        setSession(data)
        if (isInitial) setLoading(false)

        // Poll until summary is ready (recording_url is uploaded before summary is written)
        if (isProcessing(data) && pollCountRef.current < POLL_MAX_ATTEMPTS) {
          pollCountRef.current += 1
          pollTimerRef.current = setTimeout(() => fetchSession(), POLL_INTERVAL_MS)
        }
      } catch {
        if (isInitial) { setNotFound(true); setLoading(false) }
      }
    }

    fetchSession(true)
    return () => { if (pollTimerRef.current) clearTimeout(pollTimerRef.current) }
  }, [sessionId])

  if (loading) return <PageContainer className="max-w-4xl"><div className="space-y-4">{[...Array(4)].map((_, i) => <Skeleton key={i} className="h-40" />)}</div></PageContainer>
  if (notFound || !session) return <PageContainer><EmptyState icon="AlertCircle" message="Session Not Found" description="The requested session could not be found." actionLabel="Back to Dashboard" actionTo="/dashboard" /></PageContainer>

  return (
    <PageContainer className="max-w-4xl">
      <div className="space-y-8">
        <SessionDetailHeader session={session} />

        {isProcessing(session) && (
          <div className="flex items-center gap-3 rounded-lg border border-amber-200 bg-amber-50/60 dark:border-amber-800 dark:bg-amber-950/30 px-4 py-3">
            <SafeIcon name="Loader2" size={16} className="text-amber-600 dark:text-amber-400 animate-spin flex-shrink-0" />
            <p className="text-sm text-amber-700 dark:text-amber-300">
              {isQuickConsult(session)
                ? 'AI is generating a consultation summary — it will appear automatically.'
                : 'AI is analysing the session — summary and recording will appear automatically.'}
            </p>
          </div>
        )}

        {/* Quick Consult: brief summary only */}
        {isQuickConsult(session) ? (
          <>
            <div className="space-y-4">
              <h2 className="text-2xl font-semibold text-foreground">Consultation Summary</h2>
              {session.quick_summary
                ? (
                  <div className="rounded-lg border border-violet-200 dark:border-violet-800 bg-violet-50/40 dark:bg-violet-950/20 px-5 py-4">
                    <p className="text-sm text-foreground leading-relaxed whitespace-pre-wrap">{session.quick_summary}</p>
                  </div>
                )
                : <div className="flex items-center gap-2 text-sm text-muted-foreground italic"><SafeIcon name="Loader2" size={14} className="animate-spin" />Generating summary…</div>
              }
            </div>
            <div className={`grid gap-6 ${(session.attachments?.length ?? 0) > 0 ? 'grid-cols-1 md:grid-cols-2' : 'grid-cols-1'}`}>
              <div className="space-y-4">
                <h2 className="text-2xl font-semibold text-foreground">Conversation Transcript</h2>
                <TranscriptPanel conversation={session.conversation} />
              </div>
              {(session.attachments?.length ?? 0) > 0 && (
                <div className="space-y-4">
                  <h2 className="text-2xl font-semibold text-foreground">Captured Photos</h2>
                  <PhotoGallery attachments={session.attachments} />
                </div>
              )}
            </div>
            <div className="space-y-4">
              <h2 className="text-2xl font-semibold text-foreground">Actions Done</h2>
              <ActionsSection conversation={session.conversation} />
            </div>
          </>
        ) : (
          /* Clinical session: full SOAP + reasoning + recording + EHR */
          <>
            <div className="space-y-4">
              <h2 className="text-2xl font-semibold text-foreground">Clinical Summary (SOAP)</h2>
              {session.summary
                ? <SOAPNoteSection soapNote={session.summary.soap_note} recommendedActions={session.summary.recommended_actions} />
                : <div className="flex items-center gap-2 text-sm text-muted-foreground italic"><SafeIcon name="Loader2" size={14} className="animate-spin" />Generating clinical summary…</div>
              }
            </div>
            {session.summary?.gemini_reasoning && (
              <div className="space-y-4">
                <h2 className="text-2xl font-semibold text-foreground">Minerva Reasoning</h2>
                <ReasoningSection
                  reasoning={session.summary.gemini_reasoning}
                  multimodalInsights={session.summary.multimodal_insights}
                />
              </div>
            )}
            <div className={`grid gap-6 ${(session.attachments?.length ?? 0) > 0 ? 'grid-cols-1 md:grid-cols-2' : 'grid-cols-1'}`}>
              <div className="space-y-4">
                <h2 className="text-2xl font-semibold text-foreground">Conversation Transcript</h2>
                <TranscriptPanel conversation={session.conversation} />
              </div>
              {(session.attachments?.length ?? 0) > 0 && (
                <div className="space-y-4">
                  <h2 className="text-2xl font-semibold text-foreground">Captured Photos</h2>
                  <PhotoGallery attachments={session.attachments} />
                </div>
              )}
            </div>
            {(session.recording_url || isProcessing(session)) && (
              <div className="space-y-4">
                <h2 className="text-2xl font-semibold text-foreground">Session Recording</h2>
                {session.recording_url ? (
                  <div className="rounded-lg overflow-hidden border border-border bg-black">
                    <video
                      src={session.recording_url}
                      controls
                      className="w-full max-h-[480px]"
                      preload="metadata"
                    />
                  </div>
                ) : (
                  <div className="flex items-center gap-2 rounded-lg border border-border bg-muted/30 px-4 py-6 text-sm text-muted-foreground">
                    <SafeIcon name="Loader2" size={14} className="animate-spin" />
                    Rendering session recording…
                  </div>
                )}
              </div>
            )}
            <div className="space-y-4">
              <h2 className="text-2xl font-semibold text-foreground">Actions Done</h2>
              <ActionsSection conversation={session.conversation} />
            </div>
            <div className="space-y-4">
              <h2 className="text-2xl font-semibold text-foreground">EHR Sync</h2>
              <EHRSyncSection session={session} />
            </div>
          </>
        )}
      </div>
    </PageContainer>
  )
}
