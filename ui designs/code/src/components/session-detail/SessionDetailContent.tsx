
'use client'

import { useState, useEffect, useMemo } from 'react'
import { MOCK_SESSIONS, getSessionById, type ClinicalSession } from '@/data/session'
import SessionDetailHeader from './SessionDetailHeader'
import TranscriptPanel from './TranscriptPanel'
import PhotoGallery from './PhotoGallery'
import SOAPNoteSection from './SOAPNoteSection'
import ReasoningSection from './ReasoningSection'
import PageContainer from '@/components/common/PageContainer'
import EmptyState from '@/components/common/EmptyState'

export default function SessionDetailContent() {
  const [isClient, setIsClient] = useState(true)
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [session, setSession] = useState<ClinicalSession | null>(null)

  // Get default session for SSG
  const defaultSession = useMemo(() => {
    return MOCK_SESSIONS[0] || null
  }, [])

  // Initialize with default session for SSG
  useEffect(() => {
    setIsClient(false)

    // Get session ID from URL query parameter
    if (typeof window !== 'undefined') {
      const params = new URLSearchParams(window.location.search)
      const id = params.get('id')
      setSessionId(id)

      // Fetch session data if ID provided, otherwise use default
      if (id) {
        const foundSession = getSessionById(id)
        if (foundSession) {
          setSession(foundSession)
        } else {
          setSession(defaultSession)
        }
      } else {
        setSession(defaultSession)
      }
    }

    // Trigger client-side enhancements
    const raf = requestAnimationFrame(() => {
      setIsClient(true)
    })

    return () => cancelAnimationFrame(raf)
  }, [defaultSession])

  // Use default session during SSG
  const displaySession = session || defaultSession

  if (!displaySession) {
    return (
      <PageContainer>
        <EmptyState
          icon="AlertCircle"
          message="Session Not Found"
          description="The requested session could not be found. Please return to the dashboard."
          actionLabel="Back to Dashboard"
          actionHref="./dashboard.html"
        />
      </PageContainer>
    )
  }

  return (
    <PageContainer className="max-w-4xl">
      <div className="space-y-8">
        {/* Session Header */}
        <SessionDetailHeader session={displaySession} isClient={isClient} />

        {/* Transcript Section */}
        <div className="space-y-4">
          <h2 className="text-2xl font-semibold text-foreground">Conversation Transcript</h2>
          <TranscriptPanel transcript={displaySession.transcript} isClient={isClient} />
        </div>

        {/* Photos Section */}
        {displaySession.attachments && displaySession.attachments.length > 0 && (
          <div className="space-y-4">
            <h2 className="text-2xl font-semibold text-foreground">Captured Photos</h2>
            <PhotoGallery attachments={displaySession.attachments} isClient={isClient} />
          </div>
        )}

        {/* SOAP Notes Section */}
        {displaySession.summary && (
          <div className="space-y-4">
            <h2 className="text-2xl font-semibold text-foreground">Clinical Summary (SOAP)</h2>
            <SOAPNoteSection summary={displaySession.summary} isClient={isClient} />
          </div>
        )}

        {/* Reasoning Section */}
        {displaySession.reasoning && (
          <div className="space-y-4">
            <h2 className="text-2xl font-semibold text-foreground">AI Reasoning</h2>
            <ReasoningSection reasoning={displaySession.reasoning} isClient={isClient} />
          </div>
        )}
      </div>
    </PageContainer>
  )
}
