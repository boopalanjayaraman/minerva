import { useState } from 'react'
import { Button } from '@/components/ui/button'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Input } from '@/components/ui/input'
import SafeIcon from '@/components/common/SafeIcon'

interface AuditFiltersProps {
  selectedEventType: string | null
  onEventTypeChange: (type: string | null) => void
  dateRange: { from: Date | null; to: Date | null }
  onDateRangeChange: (range: { from: Date | null; to: Date | null }) => void
  onClearFilters: () => void
  hasActiveFilters: boolean
}

const EVENT_TYPES = [
  { value: 'VIEW_DASHBOARD', label: 'View Dashboard' },
  { value: 'VIEW_SESSION', label: 'View Session' },
  { value: 'START_SESSION', label: 'Start Session' },
  { value: 'CAPTURE_PHOTO', label: 'Capture Photo' },
  { value: 'END_SESSION', label: 'End Session' },
  { value: 'LOGIN', label: 'Login' },
  { value: 'LOGOUT', label: 'Logout' },
  { value: 'EHR_SYNC_SUCCESS', label: 'EHR Synced' },
  { value: 'EHR_SYNC_FAILED', label: 'EHR Failed' },
  { value: 'EHR_SYNC_RETRY', label: 'EHR Retry' },
]

export default function AuditFilters({
  selectedEventType,
  onEventTypeChange,
  dateRange,
  onDateRangeChange,
  onClearFilters,
  hasActiveFilters,
}: AuditFiltersProps) {
  const [_showDatePicker, setShowDatePicker] = useState(false)

  const handleFromDateChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const date = e.target.value ? new Date(e.target.value) : null
    onDateRangeChange({ ...dateRange, from: date })
  }

  const handleToDateChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const date = e.target.value ? new Date(e.target.value) : null
    onDateRangeChange({ ...dateRange, to: date })
  }

  const formatDateForInput = (date: Date | null) => {
    if (!date) return ''
    return date.toISOString().split('T')[0]
  }

  return (
    <div className="bg-card border border-border rounded-lg p-4 space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="font-semibold text-foreground">Filters</h3>
        {hasActiveFilters && (
          <button
            onClick={onClearFilters}
            className="text-sm text-primary hover:underline flex items-center gap-1"
          >
            <SafeIcon name="X" size={14} />
            Clear all
          </button>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {/* Event Type Filter */}
        <div className="space-y-2">
          <label className="text-sm font-medium text-foreground">Event Type</label>
          <Select value={selectedEventType || '__all__'} onValueChange={(value) => {
            onEventTypeChange(value === '__all__' ? null : value)
          }}>
            <SelectTrigger>
              <SelectValue placeholder="All events" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="__all__">All events</SelectItem>
              {EVENT_TYPES.map(type => (
                <SelectItem key={type.value} value={type.value}>
                  {type.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        {/* From Date Filter */}
        <div className="space-y-2">
          <label className="text-sm font-medium text-foreground">From Date</label>
          <Input
            type="date"
            value={formatDateForInput(dateRange.from)}
            onChange={handleFromDateChange}
            className="w-full"
          />
        </div>

        {/* To Date Filter */}
        <div className="space-y-2">
          <label className="text-sm font-medium text-foreground">To Date</label>
          <Input
            type="date"
            value={formatDateForInput(dateRange.to)}
            onChange={handleToDateChange}
            className="w-full"
          />
        </div>
      </div>
    </div>
  )
}
