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
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-muted-foreground">
              <span className="flex items-center gap-1.5"><SafeIcon name="FileText" size={16} />Session ID: {session.session_id}</span>
              {session.patient_id && (
                <span className="flex items-center gap-1.5"><SafeIcon name="User" size={16} />Patient ID: <span className="font-mono font-semibold text-foreground">{session.patient_id}</span></span>
              )}
            </div>
          </div>
          <div className="flex items-center gap-2">
            {session.source === 'hardware' ? (
              <span className="inline-flex items-center gap-1 text-xs font-medium px-2.5 py-1 rounded-full bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-300">
                <SafeIcon name="Cpu" size={12} />Device
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 text-xs font-medium px-2.5 py-1 rounded-full bg-sky-100 text-sky-700 dark:bg-sky-900/30 dark:text-sky-300">
                <SafeIcon name="Globe" size={12} />Web
              </span>
            )}
            <SessionStatusBadge status={session.status} size="md" />
          </div>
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
