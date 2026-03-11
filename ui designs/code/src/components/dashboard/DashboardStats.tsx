
import { Card, CardContent } from '@/components/ui/card'
import SafeIcon from '@/components/common/SafeIcon'
import type { ClinicalSession } from '@/data/session'

interface DashboardStatsProps {
  sessions: ClinicalSession[]
}

export default function DashboardStats({ sessions }: DashboardStatsProps) {
  const activeSessions = sessions.filter((s) => s.status === 'active').length
  const completedSessions = sessions.filter((s) => s.status === 'completed').length
  const totalPhotos = sessions.reduce((acc, s) => acc + (s.attachments?.length || 0), 0)
  
  // Recent activity: sessions from the last 24 hours (mock comparison)
  const last24h = sessions.filter(s => {
    const sessionDate = new Date(s.startTime).getTime()
    const now = new Date().getTime()
    // 24 hours in ms = 86400000
    return (now - sessionDate) < 86400000
  }).length

  const stats = [
    {
      label: 'Total Sessions',
      value: sessions.length.toString(),
      icon: 'Folder',
      color: 'text-primary',
      bgColor: 'bg-primary/10',
    },
    {
      label: 'Active Now',
      value: activeSessions.toString(),
      icon: 'Activity',
      color: 'text-success',
      bgColor: 'bg-success/10',
    },
    {
      label: 'Completed',
      value: completedSessions.toString(),
      icon: 'CheckCircle2',
      color: 'text-muted-foreground',
      bgColor: 'bg-muted',
    },
    {
      label: 'Total Photos',
      value: totalPhotos.toString(),
      icon: 'Camera',
      color: 'text-blue-500',
      bgColor: 'bg-blue-500/10',
    },
  ]

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
      {stats.map((stat) => (
        <Card key={stat.label} className="border-none shadow-sm bg-card/50">
          <CardContent className="p-6 flex items-center gap-4">
            <div className={`p-3 rounded-xl ${stat.bgColor} ${stat.color}`}>
              <SafeIcon name={stat.icon} size={24} />
            </div>
            <div>
              <p className="text-sm font-medium text-muted-foreground uppercase tracking-wider">
                {stat.label}
              </p>
              <h3 className="text-3xl font-bold text-foreground">
                {stat.value}
              </h3>
            </div>
          </CardContent>
        </Card>
      ))}
    </div>
  )
}
