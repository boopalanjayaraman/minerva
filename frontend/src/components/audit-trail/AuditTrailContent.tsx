import { useState, useEffect } from 'react'
import PageContainer from '@/components/common/PageContainer'
import AuditFilters from './AuditFilters'
import AuditTable from './AuditTable'
import AuditPagination from './AuditPagination'
import { Skeleton } from '@/components/ui/skeleton'
import SafeIcon from '@/components/common/SafeIcon'
import { auditService } from '@/services/auditService'
import type { AuditLogEntry } from '@/types/audit'

const ITEMS_PER_PAGE = 10

export default function AuditTrailContent() {
  const [logs, setLogs] = useState<AuditLogEntry[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [page, setPage] = useState(1)
  const [eventType, setEventType] = useState<string | null>(null)
  const [dateRange, setDateRange] = useState<{ from: Date | null; to: Date | null }>({ from: null, to: null })

  useEffect(() => {
    setLoading(true)
    setError(null)
    auditService.getAuditLogs({
      limit: ITEMS_PER_PAGE,
      skip: (page - 1) * ITEMS_PER_PAGE,
      event_type: eventType || undefined,
      from_date: dateRange.from?.toISOString(),
      to_date: dateRange.to?.toISOString(),
    })
      .then(res => { setLogs(res.items); setTotal(res.total) })
      .catch(() => setError('Failed to load audit logs. Please try again.'))
      .finally(() => setLoading(false))
  }, [page, eventType, dateRange])

  useEffect(() => { setPage(1) }, [eventType, dateRange])

  const totalPages = Math.ceil(total / ITEMS_PER_PAGE)
  const hasFilters = !!(eventType || dateRange.from || dateRange.to)
  const start = total === 0 ? 0 : (page - 1) * ITEMS_PER_PAGE + 1
  const end = Math.min(page * ITEMS_PER_PAGE, total)

  return (
    <PageContainer>
      <div className="space-y-6">
        <div className="space-y-2">
          <h1 className="text-3xl font-bold text-foreground">Audit Trail</h1>
          <p className="text-muted-foreground">View and filter all system activities and compliance events</p>
        </div>
        <AuditFilters selectedEventType={eventType} onEventTypeChange={setEventType} dateRange={dateRange} onDateRangeChange={setDateRange} onClearFilters={() => { setEventType(null); setDateRange({ from: null, to: null }) }} hasActiveFilters={hasFilters} />
        {error ? (
          <div className="flex items-center gap-3 rounded-lg border border-red-200 bg-red-50/60 dark:border-red-800 dark:bg-red-950/30 px-4 py-4">
            <SafeIcon name="AlertCircle" size={16} className="text-red-600 dark:text-red-400 flex-shrink-0" />
            <p className="text-sm text-red-700 dark:text-red-300">{error}</p>
          </div>
        ) : loading ? (
          <div className="space-y-2">{[...Array(5)].map((_, i) => <Skeleton key={i} className="h-12" />)}</div>
        ) : total === 0 ? (
          <div className="text-center py-16 border border-border rounded-lg bg-muted/20">
            <SafeIcon name="Shield" size={40} className="text-muted-foreground/40 mx-auto mb-3" />
            <p className="text-muted-foreground font-medium mb-1">No audit entries found</p>
            {hasFilters
              ? <button onClick={() => { setEventType(null); setDateRange({ from: null, to: null }) }} className="text-primary hover:underline text-sm">Clear filters</button>
              : <p className="text-sm text-muted-foreground/60">Activity will appear here once sessions are started.</p>
            }
          </div>
        ) : (
          <>
            <div className="text-sm text-muted-foreground">Showing {start}–{end} of {total} entries</div>
            <AuditTable logs={logs} />
            {totalPages > 1 && <AuditPagination currentPage={page} totalPages={totalPages} onPageChange={setPage} />}
          </>
        )}
      </div>
    </PageContainer>
  )
}
