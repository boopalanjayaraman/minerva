import type { AuditLogEntry } from '@/types/audit'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Badge } from '@/components/ui/badge'
import SafeIcon from '@/components/common/SafeIcon'

const EVENT_CONFIG: Record<string, { label: string; icon: string; color: string }> = {
  LOGIN: { label: 'Login', icon: 'LogIn', color: 'bg-green-100 text-green-800' },
  LOGOUT: { label: 'Logout', icon: 'LogOut', color: 'bg-red-100 text-red-800' },
  START_SESSION: { label: 'Start Session', icon: 'Play', color: 'bg-green-100 text-green-800' },
  END_SESSION: { label: 'End Session', icon: 'Square', color: 'bg-orange-100 text-orange-800' },
  VIEW_DASHBOARD: { label: 'View Dashboard', icon: 'LayoutDashboard', color: 'bg-blue-100 text-blue-800' },
  VIEW_SESSION: { label: 'View Session', icon: 'FileText', color: 'bg-blue-100 text-blue-800' },
  CAPTURE_PHOTO: { label: 'Capture Photo', icon: 'Camera', color: 'bg-purple-100 text-purple-800' },
  VIEW_AUDIT: { label: 'View Audit', icon: 'Shield', color: 'bg-gray-100 text-gray-800' },
  EHR_SYNC_SUCCESS: { label: 'EHR Synced', icon: 'CheckCircle2', color: 'bg-green-100 text-green-800' },
  EHR_SYNC_FAILED: { label: 'EHR Failed', icon: 'AlertCircle', color: 'bg-red-100 text-red-800' },
  EHR_SYNC_RETRY: { label: 'EHR Retry', icon: 'RefreshCw', color: 'bg-orange-100 text-orange-800' },
}

function formatTs(ts: string) {
  try { return new Date(ts).toLocaleString('en-US', { year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: true }) } catch { return ts }
}

interface Props { logs: AuditLogEntry[] }
export default function AuditTable({ logs }: Props) {
  return (
    <div className="border border-border rounded-lg overflow-hidden">
      <Table>
        <TableHeader>
          <TableRow className="bg-muted/50">
            <TableHead className="font-semibold">Timestamp</TableHead>
            <TableHead className="font-semibold">User</TableHead>
            <TableHead className="font-semibold">Event Type</TableHead>
            <TableHead className="font-semibold">Object</TableHead>
            <TableHead className="font-semibold">Reference</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {logs.map((log, i) => {
            const cfg = EVENT_CONFIG[log.event_type] || { label: log.event_type, icon: 'AlertCircle', color: 'bg-gray-100 text-gray-800' }
            const objectCell = log.object_type
              ? log.object_id
                ? `${log.object_type} / ${log.object_id.slice(0, 8)}…`
                : log.object_type
              : '—'
            const refCell = log.ref_type
              ? log.ref_id
                ? `${log.ref_type} / ${log.ref_id.slice(0, 8)}…`
                : log.ref_type
              : '—'
            return (
              <TableRow key={log.id || i} className="hover:bg-muted/50 transition-colors">
                <TableCell className="text-sm text-muted-foreground whitespace-nowrap">{formatTs(log.timestamp)}</TableCell>
                <TableCell className="text-sm font-medium">{log.user_email}</TableCell>
                <TableCell>
                  <Badge variant="outline" className={`gap-1.5 ${cfg.color}`}>
                    <SafeIcon name={cfg.icon} size={14} />{cfg.label}
                  </Badge>
                </TableCell>
                <TableCell className="text-sm text-foreground font-mono">{objectCell}</TableCell>
                <TableCell className="text-sm text-muted-foreground font-mono">{refCell}</TableCell>
              </TableRow>
            )
          })}
        </TableBody>
      </Table>
    </div>
  )
}
