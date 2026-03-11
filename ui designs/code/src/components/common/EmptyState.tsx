
import { Button } from '@/components/ui/button'
import SafeIcon from '@/components/common/SafeIcon'

interface EmptyStateProps {
  icon?: string
  message: string
  description?: string
  actionLabel?: string
  actionHref?: string
}

export default function EmptyState({
  icon = 'Inbox',
  message,
  description,
  actionLabel,
  actionHref,
}: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center py-12 px-4 text-center">
      <div className="w-16 h-16 rounded-full bg-muted flex items-center justify-center mb-4">
        <SafeIcon name={icon} size={32} className="text-muted-foreground" />
      </div>
      <h3 className="text-lg font-semibold text-foreground mb-2">{message}</h3>
      {description && (
        <p className="text-sm text-muted-foreground max-w-md mb-6">{description}</p>
      )}
      {actionLabel && actionHref && (
        <a href={actionHref}>
          <Button>{actionLabel}</Button>
        </a>
      )}
    </div>
  )
}
