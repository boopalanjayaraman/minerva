import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
interface SessionStatusBadgeProps { status: 'active' | 'completed' | 'deleted'; size?: 'sm' | 'md'; className?: string }
export default function SessionStatusBadge({ status, size = 'md', className }: SessionStatusBadgeProps) {
  const sizeClasses = { sm: 'text-xs px-2 py-0.5', md: 'text-sm px-2.5 py-1' }
  const isActive = status === 'active'
  const isDeleted = status === 'deleted'
  return (
    <Badge className={cn(sizeClasses[size], isActive ? 'status-active' : isDeleted ? 'bg-destructive/10 text-destructive border-destructive/20' : 'status-completed', className)}>
      <span className="flex items-center gap-1.5">
        <span className={cn('w-2 h-2 rounded-full', isActive ? 'bg-success animate-pulse' : isDeleted ? 'bg-destructive' : 'bg-muted-foreground')} />
        {isActive ? 'Active' : isDeleted ? 'Deleted' : 'Completed'}
      </span>
    </Badge>
  )
}
