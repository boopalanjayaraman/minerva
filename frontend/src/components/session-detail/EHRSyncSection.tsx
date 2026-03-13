import { useState } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import SafeIcon from '@/components/common/SafeIcon'
import type { Session } from '@/types/session'

interface Props { session: Session }

const STATUS_CONFIG = {
  success:        { label: 'Synced',      icon: 'CheckCircle2', color: 'bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-300',   border: 'border-green-200 dark:border-green-800',   bg: 'bg-green-50/40 dark:bg-green-950/20'   },
  failed:         { label: 'Failed',      icon: 'AlertCircle',  color: 'bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-300',           border: 'border-red-200 dark:border-red-800',       bg: 'bg-red-50/40 dark:bg-red-950/20'       },
  pending:        { label: 'Pending',     icon: 'Loader2',      color: 'bg-amber-100 text-amber-800 dark:bg-amber-900/30 dark:text-amber-300',   border: 'border-amber-200 dark:border-amber-800',   bg: 'bg-amber-50/40 dark:bg-amber-950/20'   },
  not_applicable: { label: 'N/A',         icon: 'Minus',        color: 'bg-muted text-muted-foreground',                                         border: 'border-border',                            bg: 'bg-muted/20'                           },
}

function formatTs(ts: string) {
  try { return new Date(ts).toLocaleString('en-US', { year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' }) } catch { return ts }
}

export default function EHRSyncSection({ session }: Props) {
  const [showPayload, setShowPayload] = useState(false)
  const cfg = STATUS_CONFIG[session.ehr_sync_status] ?? STATUS_CONFIG.pending

  return (
    <Card className={`border-2 ${cfg.border} ${cfg.bg}`}>
      <CardHeader className="pb-3">
        <CardTitle className="flex items-center justify-between gap-2 text-base">
          <span className="flex items-center gap-2">
            <SafeIcon name="Database" size={18} className="text-muted-foreground" />
            EHR Record (OpenEHR / EHRbase)
          </span>
          <Badge variant="outline" className={`gap-1.5 ${cfg.color}`}>
            <SafeIcon name={cfg.icon} size={13} className={session.ehr_sync_status === 'pending' ? 'animate-spin' : ''} />
            {cfg.label}
          </Badge>
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {/* IDs row */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          {session.ehr_id && (
            <div className="rounded-md border border-border bg-background/60 px-3 py-2">
              <p className="text-xs text-muted-foreground mb-0.5">EHR ID</p>
              <p className="text-xs font-mono text-foreground break-all">{session.ehr_id}</p>
            </div>
          )}
          {session.ehr_composition_id && (
            <div className="rounded-md border border-border bg-background/60 px-3 py-2">
              <p className="text-xs text-muted-foreground mb-0.5">Composition UID</p>
              <p className="text-xs font-mono text-foreground break-all">{session.ehr_composition_id}</p>
            </div>
          )}
          {session.ehr_synced_at && (
            <div className="rounded-md border border-border bg-background/60 px-3 py-2">
              <p className="text-xs text-muted-foreground mb-0.5">Synced At</p>
              <p className="text-xs text-foreground">{formatTs(session.ehr_synced_at)}</p>
            </div>
          )}
        </div>

        {/* Error message */}
        {session.ehr_sync_status === 'failed' && session.ehr_error && (
          <div className="rounded-md border border-red-200 dark:border-red-800 bg-red-50/60 dark:bg-red-950/30 px-3 py-2">
            <p className="text-xs font-medium text-red-700 dark:text-red-300 mb-1">Sync Error</p>
            <p className="text-xs text-red-600 dark:text-red-400 font-mono">{session.ehr_error}</p>
          </div>
        )}

        {/* EHR Request payload */}
        {session.ehr_request_payload && (
          <div>
            <button
              onClick={() => setShowPayload(v => !v)}
              className="flex items-center gap-1.5 text-xs text-primary hover:underline"
            >
              <SafeIcon name={showPayload ? 'ChevronUp' : 'ChevronDown'} size={14} />
              {showPayload ? 'Hide' : 'Show'} EHR Request Payload
            </button>
            {showPayload && (
              <pre className="mt-2 rounded-md border border-border bg-muted/30 p-3 text-xs font-mono text-foreground overflow-x-auto max-h-80">
                {JSON.stringify(session.ehr_request_payload, null, 2)}
              </pre>
            )}
          </div>
        )}

        {/* Agent reasoning */}
        {session.ehr_agent_reasoning && (
          <div className="rounded-md border border-border bg-background/60 px-3 py-2">
            <p className="text-xs font-medium text-muted-foreground mb-1">Agent Reasoning</p>
            <p className="text-xs text-foreground leading-relaxed">{session.ehr_agent_reasoning}</p>
          </div>
        )}
      </CardContent>
    </Card>
  )
}
