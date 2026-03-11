import { Button } from '@/components/ui/button'
import SafeIcon from '@/components/common/SafeIcon'

interface SessionControlsProps {
  isRecording: boolean
  isLoading: boolean
  onStart: () => void
  onEnd: () => void
  onCapture: () => void
  isClient: boolean
}

export default function SessionControls({
  isRecording,
  isLoading,
  onStart,
  onEnd,
  onCapture,
  isClient,
}: SessionControlsProps) {
  return (
    <div className={`bg-background px-4 py-6 border-t border-border flex flex-wrap gap-4 items-center justify-center transition-opacity duration-300 ${
      isClient ? 'opacity-100' : 'opacity-50'
    }`}>
      {!isRecording ? (
        <Button
          onClick={onStart}
          disabled={isLoading || !isClient}
          size="lg"
          className="gap-2 min-w-48 bg-primary hover:bg-primary/90"
        >
          <SafeIcon name="PlayCircle" size={22} />
          Start Live Session
        </Button>
      ) : (
        <div className="flex flex-wrap gap-3 items-center">
          <Button
            onClick={onCapture}
            disabled={isLoading || !isClient}
            size="lg"
            variant="outline"
            className="gap-2 border-primary/50 text-primary hover:bg-primary/10"
          >
            <SafeIcon name="Camera" size={20} />
            Capture Photo
          </Button>

          <Button
            onClick={onEnd}
            disabled={isLoading || !isClient}
            size="lg"
            variant="destructive"
            className="gap-2 min-w-48 shadow-lg shadow-destructive/20"
          >
            <SafeIcon name="StopCircle" size={20} />
            End Session
          </Button>

          <div className="hidden sm:flex items-center gap-3 px-4 py-2.5 bg-muted rounded-full ml-2">
            <div className="flex items-center gap-1.5">
              <span className="relative flex h-2 w-2">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-destructive opacity-75"></span>
                <span className="relative inline-flex rounded-full h-2 w-2 bg-destructive"></span>
              </span>
              <span className="text-[10px] font-bold text-muted-foreground uppercase tracking-widest leading-none">REC.</span>
            </div>
            <div className="w-px h-3 bg-border" />
            <span className="text-[10px] font-bold text-muted-foreground uppercase tracking-widest leading-none">AUDIO ON</span>
          </div>
        </div>
      )}
    </div>
  )
}
