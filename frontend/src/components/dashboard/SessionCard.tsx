import { useNavigate } from 'react-router-dom'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Button } from '@/components/ui/button'
import SessionStatusBadge from '@/components/common/SessionStatusBadge'
import SafeIcon from '@/components/common/SafeIcon'
import type { Session } from '@/types/session'
interface Props { session: Session }
export default function SessionCard({ session }: Props) {
  const navigate = useNavigate()
  const formatDate = (d: string) => { try { return new Date(d).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' }) } catch { return d } }
  const formatTime = (d: string) => { try { return new Date(d).toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit', hour12: true }) } catch { return '' } }
  const go = () => navigate(`/sessions/${session.session_id}`)
  return (
    <Card className="cursor-pointer transition-all hover:shadow-lg hover:border-primary/50" onClick={go} role="button" tabIndex={0} onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') go() }}>
      <CardHeader className="pb-3">
        <div className="flex items-start justify-between gap-2">
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-1 flex-wrap">
              <code className="text-xs font-mono bg-muted px-2 py-1 rounded text-muted-foreground">{session.session_id.slice(0, 8)}</code>
              <SessionStatusBadge status={session.status} size="sm" />
              {session.session_type === 'quick_consult' && (
                <span className="inline-flex items-center gap-1 text-xs font-medium px-2 py-0.5 rounded-full bg-violet-100 text-violet-700 dark:bg-violet-900/30 dark:text-violet-300">
                  <SafeIcon name="Zap" size={10} />Quick Consult
                </span>
              )}
              {session.source === 'hardware' ? (
                <span className="inline-flex items-center gap-1 text-xs font-medium px-2 py-0.5 rounded-full bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-300">
                  <SafeIcon name="Cpu" size={10} />Device
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 text-xs font-medium px-2 py-0.5 rounded-full bg-sky-100 text-sky-700 dark:bg-sky-900/30 dark:text-sky-300">
                  <SafeIcon name="Globe" size={10} />Web
                </span>
              )}
            </div>
            <CardTitle className="text-lg line-clamp-2">{session.title || 'Untitled Session'}</CardTitle>
          </div>
          <SafeIcon name="ChevronRight" size={20} className="text-muted-foreground flex-shrink-0 mt-1" />
        </div>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="flex items-center gap-2 text-sm text-muted-foreground">
          <SafeIcon name="Calendar" size={16} /><span>{formatDate(session.created_at)}</span>
          <span className="text-xs">•</span>
          <SafeIcon name="Clock" size={16} /><span>{formatTime(session.created_at)}</span>
        </div>
        {(session.conversation?.length ?? 0) > 0 && (
          <div className="pt-2 border-t border-border">
            <p className="text-xs text-muted-foreground font-medium mb-1">{session.conversation.length} turn{session.conversation.length !== 1 ? 's' : ''}</p>
            <p className="text-sm text-foreground line-clamp-2">{session.conversation[0]?.content || 'No transcript available'}</p>
          </div>
        )}
        {(photoCount => photoCount > 0 && (
          <div className="flex items-center gap-2 text-xs text-muted-foreground pt-2 border-t border-border">
            <SafeIcon name="Image" size={14} /><span>{photoCount} photo{photoCount !== 1 ? 's' : ''}</span>
          </div>
        ))(session.attachment_count ?? session.attachments?.length ?? 0)}
        <Button variant="outline" size="sm" className="w-full mt-2" onClick={e => { e.stopPropagation(); go() }}>
          View Details <SafeIcon name="ArrowRight" size={14} className="ml-1" />
        </Button>
      </CardContent>
    </Card>
  )
}
