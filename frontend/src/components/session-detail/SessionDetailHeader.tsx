import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import SessionStatusBadge from '@/components/common/SessionStatusBadge'
import SafeIcon from '@/components/common/SafeIcon'
import type { Session } from '@/types/session'
interface Props { session: Session }
export default function SessionDetailHeader({ session }: Props) {
  const formatDate = (d: string) => { try { return new Date(d).toLocaleString('en-US', { year: 'numeric', month: 'long', day: 'numeric', hour: '2-digit', minute: '2-digit', second: '2-digit' }) } catch { return d } }
  return (
    <Card>
      <CardHeader>
        <div className="flex items-start justify-between gap-4">
          <div className="flex-1 space-y-2">
            <CardTitle className="text-3xl">{session.title || 'Untitled Session'}</CardTitle>
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <SafeIcon name="FileText" size={16} /><span>Session ID: {session.session_id}</span>
            </div>
          </div>
          <SessionStatusBadge status={session.status} size="md" />
        </div>
      </CardHeader>
      <CardContent>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="flex items-center gap-2">
            <SafeIcon name="Calendar" size={16} className="text-muted-foreground" />
            <div><p className="text-xs text-muted-foreground">Session Date & Time</p><p className="text-sm font-medium">{formatDate(session.created_at)}</p></div>
          </div>
          <div className="flex items-center gap-2">
            <SafeIcon name="MessageSquare" size={16} className="text-muted-foreground" />
            <div><p className="text-xs text-muted-foreground">Transcript Entries</p><p className="text-sm font-medium">{session.conversation.length} turns</p></div>
          </div>
        </div>
      </CardContent>
    </Card>
  )
}
