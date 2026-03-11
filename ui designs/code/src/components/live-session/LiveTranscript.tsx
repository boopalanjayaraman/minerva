
import { useEffect, useRef } from 'react'
import { ScrollArea } from '@/components/ui/scroll-area'
import SafeIcon from '@/components/common/SafeIcon'
import type { TranscriptEntry } from '@/data/session'

interface LiveTranscriptProps {
  transcript: TranscriptEntry[]
  isClient: boolean
}

export default function LiveTranscript({
  transcript,
  isClient,
}: LiveTranscriptProps) {
  const scrollRef = useRef<HTMLDivElement>(null)

  // Auto-scroll to bottom on new messages
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight
    }
  }, [transcript])

  return (
<ScrollArea className="h-full w-full">
      <div className="p-4 space-y-4 pb-12">
        {transcript.map((entry, idx) => (
          <div
            key={idx}
            className={`flex gap-3 px-2 border-l-2 py-1 transition-all duration-500 ${
              entry.role === 'user' ? 'border-primary/20' : 'border-success/20 bg-success/5'
            } animate-in fade-in slide-in-from-bottom-2 duration-300 ${
              isClient ? 'opacity-100' : 'opacity-75'
            }`}
          >
            {/* Role Icon */}
            <div className="flex-shrink-0 mt-1">
              {entry.role === 'user' ? (
                <div className="w-6 h-6 rounded-full bg-primary/20 flex items-center justify-center">
                  <SafeIcon name="User" size={14} className="text-primary" />
                </div>
              ) : (
                <div className="w-6 h-6 rounded-full bg-success/20 flex items-center justify-center">
                  <SafeIcon name="Sparkles" size={14} className="text-success" />
                </div>
              )}
            </div>

            {/* Message Content */}
            <div className="flex-1 min-w-0">
              <div className="flex items-baseline gap-2 mb-1">
                <span className="text-xs font-semibold text-foreground capitalize">
                  {entry.role === 'user' ? 'You' : 'Gemini'}
                </span>
                <span className="text-xs text-muted-foreground">{entry.timestamp}</span>
              </div>
              <p className="text-sm text-foreground leading-relaxed break-words">
                {entry.content}
              </p>
            </div>
          </div>
        ))}
      </div>
      <div ref={scrollRef} />
    </ScrollArea>
  )
}
