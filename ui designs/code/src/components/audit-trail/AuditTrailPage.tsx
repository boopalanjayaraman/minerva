
'use client'

import { useState, useEffect, useMemo } from 'react'
import { MOCK_AUDIT_LOGS, type AuditLogEntry } from '@/data/audit'
import PageContainer from '@/components/common/PageContainer'
import AuditFilters from '@/components/audit-trail/AuditFilters'
import AuditTable from '@/components/audit-trail/AuditTable'
import AuditPagination from '@/components/audit-trail/AuditPagination'

const ITEMS_PER_PAGE = 10

export default function AuditTrailPage() {
  const [isClient, setIsClient] = useState(true)
  const [currentPage, setCurrentPage] = useState(1)
  const [selectedEventType, setSelectedEventType] = useState<string | null>(null)
  const [dateRange, setDateRange] = useState<{ from: Date | null; to: Date | null }>({
    from: null,
    to: null,
  })

  useEffect(() => {
    setIsClient(false)
    const timer = requestAnimationFrame(() => {
      setIsClient(true)
    })
    return () => cancelAnimationFrame(timer)
  }, [])

  // Filter logs based on selected criteria
  const filteredLogs = useMemo(() => {
    return MOCK_AUDIT_LOGS.filter(log => {
      // Filter by event type
      if (selectedEventType && log.eventType !== selectedEventType) {
        return false
      }

      // Filter by date range
      if (dateRange.from || dateRange.to) {
        const logDate = new Date(log.timestamp)
        if (dateRange.from && logDate < dateRange.from) {
          return false
        }
        if (dateRange.to) {
          const toDate = new Date(dateRange.to)
          toDate.setHours(23, 59, 59, 999)
          if (logDate > toDate) {
            return false
          }
        }
      }

      return true
    })
  }, [selectedEventType, dateRange])

  // Paginate filtered logs
  const totalPages = Math.ceil(filteredLogs.length / ITEMS_PER_PAGE)
  const paginatedLogs = useMemo(() => {
    const startIndex = (currentPage - 1) * ITEMS_PER_PAGE
    return filteredLogs.slice(startIndex, startIndex + ITEMS_PER_PAGE)
  }, [filteredLogs, currentPage])

  // Reset to page 1 when filters change
  useEffect(() => {
    setCurrentPage(1)
  }, [selectedEventType, dateRange])

  const handleClearFilters = () => {
    setSelectedEventType(null)
    setDateRange({ from: null, to: null })
    setCurrentPage(1)
  }

  return (
    <PageContainer className="min-h-[calc(100vh-64px)]">
      <div className="space-y-6">
        {/* Page Header */}
        <div className="space-y-2">
          <h1 className="text-3xl font-bold text-foreground">Audit Trail</h1>
          <p className="text-muted-foreground">
            View and filter all system activities and compliance events
          </p>
        </div>

        {/* Filters */}
        <AuditFilters
          selectedEventType={selectedEventType}
          onEventTypeChange={setSelectedEventType}
          dateRange={dateRange}
          onDateRangeChange={setDateRange}
          onClearFilters={handleClearFilters}
          hasActiveFilters={!!(selectedEventType || dateRange.from || dateRange.to)}
        />

        {/* Results Info */}
        <div className="text-sm text-muted-foreground">
          Showing {paginatedLogs.length > 0 ? (currentPage - 1) * ITEMS_PER_PAGE + 1 : 0} to{' '}
          {Math.min(currentPage * ITEMS_PER_PAGE, filteredLogs.length)} of {filteredLogs.length}{' '}
          entries
        </div>

        {/* Table */}
        <AuditTable logs={paginatedLogs || isClient ? paginatedLogs : []} />

        {/* Pagination */}
        {totalPages > 1 && (
          <AuditPagination
            currentPage={currentPage}
            totalPages={totalPages}
            onPageChange={setCurrentPage}
          />
        )}

        {/* Empty State */}
        {filteredLogs.length === 0 && (
          <div className="text-center py-12">
            <p className="text-muted-foreground mb-4">No audit entries found</p>
            <button
              onClick={handleClearFilters}
              className="text-primary hover:underline text-sm"
            >
              Clear filters
            </button>
          </div>
        )}
      </div>
    </PageContainer>
  )
}
