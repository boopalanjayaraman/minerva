import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import SafeIcon from '@/components/common/SafeIcon'
import PageContainer from '@/components/common/PageContainer'
import EmptyState from '@/components/common/EmptyState'
import SessionCard from './SessionCard'
import DashboardStats from './DashboardStats'
import { sessionService } from '@/services/sessionService'
import type { Session } from '@/types/session'

export default function DashboardContent() {
  const navigate = useNavigate()
  const [sessions, setSessions] = useState<Session[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    sessionService.getSessions({ limit: 50 })
      .then(setSessions)
      .catch(() => setError('Failed to load sessions'))
      .finally(() => setLoading(false))
  }, [])

  return (
    <PageContainer>
      <div className="mb-6">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div>
            <h1 className="text-3xl font-bold text-foreground">Clinical Sessions</h1>
            <p className="text-muted-foreground mt-1">{sessions.length} {sessions.length === 1 ? 'session' : 'sessions'} recorded</p>
          </div>
          <Button onClick={() => navigate('/live')} className="gap-2 w-full sm:w-auto">
            <SafeIcon name="Plus" size={18} />Start New Session
          </Button>
        </div>
      </div>

      {loading ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
          {[...Array(4)].map((_, i) => <Skeleton key={i} className="h-28" />)}
        </div>
      ) : (
        <DashboardStats sessions={sessions} />
      )}

      <div className="mb-4"><h2 className="text-xl font-semibold text-foreground">Recent Sessions</h2></div>

      {error ? (
        <div className="text-center py-8 text-destructive">{error}</div>
      ) : loading ? (
        <div className="clinical-grid">
          {[...Array(6)].map((_, i) => <Skeleton key={i} className="h-56" />)}
        </div>
      ) : sessions.length > 0 ? (
        <div className="clinical-grid">
          {sessions.filter(s => s.status !== 'deleted').map(session => <SessionCard key={session.session_id} session={session} />)}
        </div>
      ) : (
        <EmptyState icon="Inbox" message="No sessions yet" description="Start a new clinical session to begin recording observations and AI-generated summaries." actionLabel="Start New Session" actionTo="/live" />
      )}
    </PageContainer>
  )
}
