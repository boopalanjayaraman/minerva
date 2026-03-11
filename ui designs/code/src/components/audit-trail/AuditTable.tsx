
'use client'

import { type AuditLogEntry } from '@/data/audit'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Badge } from '@/components/ui/badge'
import SafeIcon from '@/components/common/SafeIcon'

interface AuditTableProps {
  logs: AuditLogEntry[]
}

const EVENT_TYPE_CONFIG: Record<string, { label: string; icon: string; color: string }> = {
  VIEW_DASHBOARD: { label: 'View Dashboard', icon: 'LayoutDashboard', color: 'bg-blue-100 text-blue-800' },
  VIEW_SESSION: { label: 'View Session', icon: 'FileText', color: 'bg-blue-100 text-blue-800' },
  START_SESSION: { label: 'Start Session', icon: 'Play', color: 'bg-green-100 text-green-800' },
  CAPTURE_PHOTO: { label: 'Capture Photo', icon: 'Camera', color: 'bg-purple-100 text-purple-800' },
  END_SESSION: { label: 'End Session', icon: 'Square', color: 'bg-orange-100 text-orange-800' },
  LOGIN: { label: 'Login', icon: 'LogIn', color: 'bg-green-100 text-green-800' },
  LOGOUT: { label: 'Logout', icon: 'LogOut', color: 'bg-red-100 text-red-800' },
}

function formatTimestamp(timestamp: string): string {
  const date = new Date(timestamp)
  return date.toLocaleString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: true,
  })
}

export default function AuditTable({ logs }: AuditTableProps) {
  return (
    <div className="border border-border rounded-lg overflow-hidden">
      <Table>
        <TableHeader>
          <TableRow className="bg-muted/50">
            <TableHead className="font-semibold">Timestamp</TableHead>
            <TableHead className="font-semibold">User</TableHead>
            <TableHead className="font-semibold">Event Type</TableHead>
            <TableHead className="font-semibold">Details</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {logs.map(log => {
            const config = EVENT_TYPE_CONFIG[log.eventType] || {
              label: log.eventType,
              icon: 'AlertCircle',
              color: 'bg-gray-100 text-gray-800',
            }

            return (
              <TableRow key={log.id} className="hover:bg-muted/50 transition-colors">
                <TableCell className="text-sm text-muted-foreground">
                  {formatTimestamp(log.timestamp)}
                </TableCell>
                <TableCell className="text-sm font-medium">{log.user}</TableCell>
                <TableCell>
                  <Badge variant="outline" className={`gap-1.5 ${config.color}`}>
                    <SafeIcon name={config.icon} size={14} />
                    {config.label}
                  </Badge>
                </TableCell>
                <TableCell className="text-sm text-foreground max-w-md truncate">
                  {log.details}
                </TableCell>
              </TableRow>
            )
          })}
        </TableBody>
      </Table>
    </div>
  )
}
