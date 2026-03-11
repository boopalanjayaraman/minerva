import { Card, CardContent } from '@/components/ui/card'
import { ScrollArea } from '@/components/ui/scroll-area'
import SafeIcon from '@/components/common/SafeIcon'
import type { ConversationTurn } from '@/types/session'
interface Props { conversation: ConversationTurn[] }
export default function TranscriptPanel({ conversation }: Props) {
  const visible = conversation.filter(t => t.type !== 'tool_call' && t.type !== 'tool_result')
  if (!visible.length) return (
    <Card><CardContent className="pt-6"><div className="flex items-center justify-center py-8 text-muted-foreground"><SafeIcon name="MessageCircle" size={20} className="mr-2" /><span>No transcript available</span></div></CardContent></Card>
  )
  const formatTs = (ts: string) => { try { return new Date(ts).toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit', second: '2-digit' }) } catch { return ts } }
  return (
    <Card>
      <CardContent className="p-0">
        <ScrollArea className="h-96 w-full transcript-scroll">
          <div className="p-6 space-y-4">
            {visible.map((entry, i) => (
              <div key={i} className="flex gap-4">
                <div className={`flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center ${entry.role === 'user' ? 'bg-primary/10 text-primary' : 'bg-success/10 text-success'}`}>
                  <SafeIcon name={entry.role === 'user' ? 'User' : 'Sparkles'} size={16} />
                </div>
                <div className="flex-1">
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-xs font-semibold text-foreground">{entry.role === 'user' ? 'Clinician' : 'Minerva AI'}</span>
                    <span className="text-xs text-muted-foreground">{formatTs(entry.timestamp)}</span>
                  </div>
                  <p className="transcript-text text-sm text-foreground bg-muted/50 rounded-lg p-3">{entry.content}</p>
                </div>
              </div>
            ))}
          </div>
        </ScrollArea>
      </CardContent>
    </Card>
  )
}
