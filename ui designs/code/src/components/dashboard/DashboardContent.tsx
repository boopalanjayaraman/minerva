
'use client'

import { useState, useEffect } from 'react'
import { Button } from '@/components/ui/button'
import SafeIcon from '@/components/common/SafeIcon'
import PageContainer from '@/components/common/PageContainer'
import EmptyState from '@/components/common/EmptyState'
import SessionCard from '@/components/dashboard/SessionCard'
import DashboardStats from '@/components/dashboard/DashboardStats'
import { MOCK_SESSIONS } from '@/data/session'
import type { ClinicalSession } from '@/data/session'

export default function DashboardContent() {
  const [isClient, setIsClient] = useState(true)
  const [sessions, setSessions] = useState<ClinicalSession[]>(MOCK_SESSIONS)

  useEffect(() => {
    setIsClient(false)
    
    // Simulate fetching sessions from API
    // In production: const response = await fetch('/api/sessions')
    // const data = await response.json()
    // setSessions(data)
    
    const timer = requestAnimationFrame(() => {
      setIsClient(true)
    })
    
    return () => cancelAnimationFrame(timer)
  }, [])

  const handleStartSession = () => {
    // Navigate to live session page
    if (typeof window !== 'undefined') {
      window.location.href = './live-session.html'
    }
  }

  const handleSessionClick = (sessionId: string) => {
    if (typeof window !== 'undefined') {
      window.location.href = `./session-detail.html?id=${sessionId}`
    }
  }

return (
    <PageContainer>
      {/* Dashboard Header */}
      <div className={`mb-6 transition-opacity duration-300 ${isClient ? 'opacity-100' : 'opacity-75'}`}>
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div>
            <h1 className="text-3xl font-bold text-foreground">Clinical Sessions</h1>
            <p className="text-muted-foreground mt-1">
              {sessions.length} {sessions.length === 1 ? 'session' : 'sessions'} recorded
            </p>
          </div>
          <Button
            onClick={handleStartSession}
            className="gap-2 w-full sm:w-auto"
            disabled={!isClient}
          >
            <SafeIcon name="Plus" size={18} />
            Start New Session
          </Button>
        </div>
</div>

      {/* Statistics Section */}
      <div className={`transition-opacity duration-300 delay-75 ${isClient ? 'opacity-100' : 'opacity-75'}`}>
        <DashboardStats sessions={sessions} />
      </div>

      <div className={`mb-4 transition-opacity duration-300 ${isClient ? 'opacity-100' : 'opacity-75'}`}>
        <h2 className="text-xl font-semibold text-foreground">Recent Sessions</h2>
      </div>

      {/* Sessions Grid */}
      {sessions.length > 0 ? (
        <div className={`clinical-grid transition-opacity duration-300 ${isClient ? 'opacity-100' : 'opacity-75'}`}>
          {sessions.map(session => (
            <SessionCard
              key={session.id}
              session={session}
              onClick={() => handleSessionClick(session.id)}
              disabled={!isClient}
            />
          ))}
        </div>
      ) : (
        <div className={`transition-opacity duration-300 ${isClient ? 'opacity-100' : 'opacity-75'}`}>
          <EmptyState
            icon="Inbox"
            message="No sessions yet"
            description="Start a new clinical session to begin recording observations and AI-generated summaries."
            actionLabel="Start New Session"
            actionHref="./live-session.html"
          />
        </div>
      )}
    </PageContainer>
  )
}
