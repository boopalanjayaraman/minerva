
import { Card, CardContent } from '@/components/ui/card'
import { ScrollArea } from '@/components/ui/scroll-area'
import SafeIcon from '@/components/common/SafeIcon'
import type { TranscriptEntry } from '@/data/session'

interface TranscriptPanelProps {
  transcript: TranscriptEntry[]
  isClient: boolean
}

export default function TranscriptPanel({ transcript, isClient }: TranscriptPanelProps) {
  if (!transcript || transcript.length === 0) {
    return (
      <Card>
        <CardContent className="pt-6">
          <div className="flex items-center justify-center py-8 text-muted-foreground">
            <SafeIcon name="MessageCircle" size={20} className="mr-2" />
            <span>No transcript available for this session</span>
          </div>
        </CardContent>
      </Card>
    )
  }

  return (
    <Card className={`transition-opacity duration-300 ${isClient ? 'opacity-100' : 'opacity-95'}`}>
      <CardContent className="p-0">
        <ScrollArea className="h-96 w-full transcript-scroll">
          <div className="p-6 space-y-4">
            {transcript.map((entry, index) => (
              <div
                key={index}
                className={`flex gap-4 ${entry.role === 'user' ? 'flex-row' : 'flex-row-reverse'}`}
              >
                {/* Avatar */}
                <div
                  className={`flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center ${
                    entry.role === 'user'
                      ? 'bg-primary/10 text-primary'
                      : 'bg-success/10 text-success'
                  }`}
                >
                  <SafeIcon
                    name={entry.role === 'user' ? 'User' : 'Sparkles'}
                    size={16}
                  />
                </div>

                {/* Message Content */}
                <div className={`flex-1 ${entry.role === 'user' ? 'text-left' : 'text-left'}`}>
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-xs font-semibold text-foreground">
                      {entry.role === 'user' ? 'Clinician' : 'Minerva AI'}
                    </span>
                    <span className="text-xs text-muted-foreground">{entry.timestamp}</span>
                  </div>
                  <p className="transcript-text text-sm text-foreground bg-muted/50 rounded-lg p-3">
                    {entry.content}
                  </p>
                </div>
              </div>
            ))}
          </div>
        </ScrollArea>
      </CardContent>
    </Card>
  )
}
