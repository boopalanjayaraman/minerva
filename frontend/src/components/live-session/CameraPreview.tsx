import { useEffect, useState } from 'react'
import SafeIcon from '@/components/common/SafeIcon'

interface CameraPreviewProps {
  cameraRef: React.RefObject<HTMLVideoElement>
  isRecording: boolean
  isClient: boolean
}

export default function CameraPreview({
  cameraRef,
  isRecording,
  isClient,
}: CameraPreviewProps) {
  const [isCameraReady, setIsCameraReady] = useState(false)

  useEffect(() => {
    if (!cameraRef.current) return

    const handleLoadedMetadata = () => {
      setIsCameraReady(true)
    }

    const video = cameraRef.current
    video.addEventListener('loadedmetadata', handleLoadedMetadata)

    return () => {
      video.removeEventListener('loadedmetadata', handleLoadedMetadata)
    }
  }, [cameraRef])

  return (
    <div className="relative w-full h-full bg-black flex items-center justify-center overflow-hidden">
      {/* Camera Feed */}
      <video
        ref={cameraRef}
        autoPlay
        playsInline
        muted
        className={`w-full h-full object-cover transition-opacity duration-300 ${
          isCameraReady || isClient ? 'opacity-100' : 'opacity-0'
        }`}
      />

      {/* Camera Loading State */}
      {(!isCameraReady || !isClient) && (
        <div className="absolute inset-0 flex flex-col items-center justify-center bg-black/80 z-10">
          <div className="w-12 h-12 rounded-full border-2 border-primary border-t-transparent animate-spin mb-4" />
          <p className="text-sm text-muted-foreground">Initializing camera...</p>
        </div>
      )}

      {/* Recording Indicator Overlay */}
      {isRecording && (
        <div className="absolute top-6 left-6 flex items-center gap-2.5 bg-black/80 backdrop-blur-md border border-white/10 px-4 py-2 rounded-full z-20 shadow-2xl">
          <span className="relative flex h-2.5 w-2.5">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-destructive opacity-75"></span>
            <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-destructive"></span>
          </span>
          <span className="text-xs font-bold text-white tracking-widest uppercase">Streaming Live</span>
        </div>
      )}

      {/* Camera Permission Denied Fallback */}
      {!isCameraReady && isClient && (
        <div className="absolute inset-0 flex flex-col items-center justify-center bg-black/90 z-10">
          <SafeIcon name="CameraOff" size={48} className="text-muted-foreground mb-4" />
          <h3 className="text-lg font-semibold text-foreground mb-2">Camera Access Required</h3>
          <p className="text-sm text-muted-foreground text-center max-w-xs">
            Please allow camera access to use the live session interface.
          </p>
        </div>
      )}
    </div>
  )
}
