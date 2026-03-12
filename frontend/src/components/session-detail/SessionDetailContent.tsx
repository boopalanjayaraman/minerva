import { useState, useEffect } from 'react'
import { useParams } from 'react-router-dom'
import PageContainer from '@/components/common/PageContainer'
import EmptyState from '@/components/common/EmptyState'
import { Skeleton } from '@/components/ui/skeleton'
import SessionDetailHeader from './SessionDetailHeader'
import TranscriptPanel from './TranscriptPanel'
import PhotoGallery from './PhotoGallery'
import SOAPNoteSection from './SOAPNoteSection'
import ReasoningSection from './ReasoningSection'
import { sessionService } from '@/services/sessionService'
import type { Session } from '@/types/session'

export default function SessionDetailContent() {
  const { sessionId } = useParams<{ sessionId: string }>()
  const [session, setSession] = useState<Session | null>(null)
  const [loading, setLoading] = useState(true)
  const [notFound, setNotFound] = useState(false)

  useEffect(() => {
    if (!sessionId) return
    sessionService.getSession(sessionId)
      .then(setSession)
      .catch(() => setNotFound(true))
      .finally(() => setLoading(false))
  }, [sessionId])

  if (loading) return <PageContainer className="max-w-4xl"><div className="space-y-4">{[...Array(4)].map((_, i) => <Skeleton key={i} className="h-40" />)}</div></PageContainer>
  if (notFound || !session) return <PageContainer><EmptyState icon="AlertCircle" message="Session Not Found" description="The requested session could not be found." actionLabel="Back to Dashboard" actionTo="/dashboard" /></PageContainer>

  return (
    <PageContainer className="max-w-4xl">
      <div className="space-y-8">
        <SessionDetailHeader session={session} />
        <div className="space-y-4">
          <h2 className="text-2xl font-semibold text-foreground">Clinical Summary (SOAP)</h2>
          {session.summary
            ? <SOAPNoteSection soapNote={session.summary.soap_note} recommendedActions={session.summary.recommended_actions} />
            : <p className="text-sm text-muted-foreground italic">Summary is being generated — refresh in a few seconds.</p>
          }
        </div>
        {session.summary?.gemini_reasoning && (
          <div className="space-y-4">
            <h2 className="text-2xl font-semibold text-foreground">AI Reasoning</h2>
            <ReasoningSection reasoning={session.summary.gemini_reasoning} />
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
        {session.recording_url && (
          <div className="space-y-4">
            <h2 className="text-2xl font-semibold text-foreground">Session Recording</h2>
            <div className="rounded-lg overflow-hidden border border-border bg-black">
              <video
                src={session.recording_url}
                controls
                className="w-full max-h-[480px]"
                preload="metadata"
              />
            </div>
          </div>
        )}
      </div>
    </PageContainer>
  )
}
