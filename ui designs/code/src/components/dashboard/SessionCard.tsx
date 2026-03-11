
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import SessionStatusBadge from '@/components/common/SessionStatusBadge'
import SafeIcon from '@/components/common/SafeIcon'
import { cn } from '@/lib/utils'
import type { ClinicalSession } from '@/data/session'

interface SessionCardProps {
  session: ClinicalSession
  onClick: () => void
  disabled?: boolean
}

export default function SessionCard({ session, onClick, disabled = false }: SessionCardProps) {
  const formatDate = (dateString: string) => {
    try {
      const date = new Date(dateString)
      return date.toLocaleDateString('en-US', {
        month: 'short',
        day: 'numeric',
        year: 'numeric',
      })
    } catch {
      return dateString
    }
  }

  const formatTime = (dateString: string) => {
    try {
      const date = new Date(dateString)
      return date.toLocaleTimeString('en-US', {
        hour: '2-digit',
        minute: '2-digit',
        hour12: true,
      })
    } catch {
      return ''
    }
  }

  const getSessionIdDisplay = (id: string) => {
    // Display short UUID prefix (e.g., "sn-7421")
    return id
  }

  return (
    <Card
      className={cn(
        'cursor-pointer transition-all hover:shadow-lg hover:border-primary/50',
        disabled && 'opacity-50 cursor-not-allowed'
      )}
      onClick={onClick}
      role="button"
      tabIndex={disabled ? -1 : 0}
      onKeyDown={(e) => {
        if (!disabled && (e.key === 'Enter' || e.key === ' ')) {
          onClick()
        }
      }}
    >
      <CardHeader className="pb-3">
        <div className="flex items-start justify-between gap-2">
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-1">
              <code className="text-xs font-mono bg-muted px-2 py-1 rounded text-muted-foreground">
                {getSessionIdDisplay(session.id)}
              </code>
              <SessionStatusBadge status={session.status} size="sm" />
            </div>
            <CardTitle className="text-lg line-clamp-2">{session.title}</CardTitle>
          </div>
          <SafeIcon name="ChevronRight" size={20} className="text-muted-foreground flex-shrink-0 mt-1" />
        </div>
      </CardHeader>

      <CardContent className="space-y-3">
        {/* Date and Time */}
        <div className="flex items-center gap-2 text-sm text-muted-foreground">
          <SafeIcon name="Calendar" size={16} />
          <span>{formatDate(session.startTime)}</span>
          <span className="text-xs">•</span>
          <SafeIcon name="Clock" size={16} />
          <span>{formatTime(session.startTime)}</span>
        </div>

        {/* Transcript Preview */}
        {session.transcript.length > 0 && (
          <div className="pt-2 border-t border-border">
            <p className="text-xs text-muted-foreground font-medium mb-1">
              {session.transcript.length} turn{session.transcript.length !== 1 ? 's' : ''}
            </p>
            <p className="text-sm text-foreground line-clamp-2">
              {session.transcript[0]?.content || 'No transcript available'}
            </p>
          </div>
        )}

        {/* Attachments Count */}
        {session.attachments.length > 0 && (
          <div className="flex items-center gap-2 text-xs text-muted-foreground pt-2 border-t border-border">
            <SafeIcon name="Image" size={14} />
            <span>{session.attachments.length} photo{session.attachments.length !== 1 ? 's' : ''}</span>
          </div>
        )}

        {/* View Button */}
        <Button
          variant="outline"
          size="sm"
          className="w-full mt-2"
          onClick={(e) => {
            e.stopPropagation()
            onClick()
          }}
          disabled={disabled}
        >
          View Details
          <SafeIcon name="ArrowRight" size={14} className="ml-1" />
        </Button>
      </CardContent>
    </Card>
  )
}
