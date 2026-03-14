import { Card, CardContent } from '@/components/ui/card'
import SafeIcon from '@/components/common/SafeIcon'
import type { Session } from '@/types/session'
interface Props { sessions: Session[]; totalCount: number }
export default function DashboardStats({ sessions, totalCount }: Props) {
  const active = sessions.filter(s => s.status === 'active').length
  const completed = sessions.filter(s => s.status === 'completed').length
  const photos = sessions.reduce((a, s) => a + (s.attachment_count ?? s.attachments?.length ?? 0), 0)
  const stats = [
    { label: 'Total Sessions', value: totalCount, icon: 'Folder', color: 'text-primary', bgColor: 'bg-primary/10' },
    { label: 'Active Now', value: active, icon: 'Activity', color: 'text-success', bgColor: 'bg-success/10' },
    { label: 'Completed', value: completed, icon: 'CheckCircle2', color: 'text-muted-foreground', bgColor: 'bg-muted' },
    { label: 'Total Photos', value: photos, icon: 'Camera', color: 'text-blue-500', bgColor: 'bg-blue-500/10' },
  ]
  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
      {stats.map(s => (
        <Card key={s.label} className="border-none shadow-sm bg-card/50">
          <CardContent className="p-6 flex items-center gap-4">
            <div className={`p-3 rounded-xl ${s.bgColor} ${s.color}`}><SafeIcon name={s.icon} size={24} /></div>
            <div>
              <p className="text-sm font-medium text-muted-foreground uppercase tracking-wider">{s.label}</p>
              <h3 className="text-3xl font-bold text-foreground">{s.value}</h3>
            </div>
          </CardContent>
        </Card>
      ))}
    </div>
  )
}
