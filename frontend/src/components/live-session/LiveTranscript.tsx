import { useEffect, useRef } from 'react'
import { ScrollArea } from '@/components/ui/scroll-area'
import SafeIcon from '@/components/common/SafeIcon'
export interface TranscriptEntry { role: 'user' | 'assistant'; content: string; timestamp: string }
interface Props { transcript: TranscriptEntry[]; isRecording: boolean }
export default function LiveTranscript({ transcript, isRecording }: Props) {
  const bottomRef = useRef<HTMLDivElement>(null)
  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [transcript])
  return (
    <ScrollArea className="h-full w-full">
      <div className="p-4 space-y-4 pb-12">
        {transcript.map((entry, idx) => (
          <div key={idx} className={`flex gap-3 px-2 border-l-2 py-1 ${entry.role === 'user' ? 'border-primary/20' : 'border-success/20 bg-success/5'} animate-in fade-in slide-in-from-bottom-2 duration-300`}>
            <div className="flex-shrink-0 mt-1">
              {entry.role === 'user' ? (
                <div className="w-6 h-6 rounded-full bg-primary/20 flex items-center justify-center"><SafeIcon name="User" size={14} className="text-primary" /></div>
              ) : (
                <div className="w-6 h-6 rounded-full bg-success/20 flex items-center justify-center"><SafeIcon name="Sparkles" size={14} className="text-success" /></div>
              )}
            </div>
            <div className="flex-1 min-w-0">
              <div className="flex items-baseline gap-2 mb-1">
                <span className="text-xs font-semibold text-foreground">{entry.role === 'user' ? 'You' : 'Minerva'}</span>
                <span className="text-xs text-muted-foreground">{entry.timestamp}</span>
              </div>
              <p className="text-sm text-foreground leading-relaxed break-words">{entry.content}</p>
            </div>
          </div>
        ))}
        <div ref={bottomRef} />
      </div>
    </ScrollArea>
  )
}
