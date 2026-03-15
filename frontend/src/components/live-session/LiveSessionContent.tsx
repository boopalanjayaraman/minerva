import { useState, useRef, useCallback, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import SafeIcon from '@/components/common/SafeIcon'
import CameraPreview from './CameraPreview'
import SessionControls from './SessionControls'
import LiveTranscript, { type TranscriptEntry } from './LiveTranscript'
import SampleScript from '@/components/common/SampleScript'
import { sessionService } from '@/services/sessionService'
import { attachmentService } from '@/services/attachmentService'
import { useMicStream } from '@/hooks/useMicStream'
import { useCameraStream } from '@/hooks/useCameraStream'
import { useAudioPlayback } from '@/hooks/useAudioPlayback'
import { useWebSocket } from '@/hooks/useWebSocket'
import { useAuth } from '@/contexts/AuthContext'

const WS_BASE = import.meta.env.VITE_WS_BASE_URL || 'ws://localhost:8000'

export default function LiveSessionContent() {
  const navigate = useNavigate()
  const { idToken } = useAuth()
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [isRecording, setIsRecording] = useState(false)
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [transcript, setTranscript] = useState<TranscriptEntry[]>([])
  const [wsUrl, setWsUrl] = useState<string | null>(null)

  const cameraRef = useRef<HTMLVideoElement>(null)
  const { isReady: cameraReady } = useCameraStream(cameraRef)
  const { enqueue: playAudio, flush: flushAudio } = useAudioPlayback()
  const { sendBinary, sendText, lastBinaryMessage, lastTextMessage } = useWebSocket(wsUrl)

  const addTranscript = useCallback((role: 'user' | 'assistant', content: string) => {
    setTranscript(prev => [...prev, { role, content, timestamp: new Date().toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit', second: '2-digit' }) }])
  }, [])

  // Play incoming audio from Gemini
  useEffect(() => { if (lastBinaryMessage) playAudio(lastBinaryMessage) }, [lastBinaryMessage])
  // Handle incoming text/control messages
  useEffect(() => {
    if (lastTextMessage) {
      try {
        const msg = JSON.parse(lastTextMessage)
        if (msg.type === 'interrupted') {
          flushAudio()
          return
        }
        if (msg.text) addTranscript(msg.role || 'assistant', msg.text)
      } catch {
        addTranscript('assistant', lastTextMessage)
      }
    }
  }, [lastTextMessage])

  const { start: startMic, stop: stopMic } = useMicStream({
    onChunk: (pcm) => { sendBinary(pcm) },
  })

  // Stream camera frames to Gemini Live at ~1 fps while recording
  useEffect(() => {
    if (!isRecording || !cameraReady) return
    const interval = setInterval(() => {
      if (!cameraRef.current) return
      const canvas = document.createElement('canvas')
      canvas.width = cameraRef.current.videoWidth
      canvas.height = cameraRef.current.videoHeight
      canvas.getContext('2d')?.drawImage(cameraRef.current, 0, 0)
      canvas.toBlob((blob) => {
        if (!blob) return
        const reader = new FileReader()
        reader.onloadend = () => {
          const base64 = (reader.result as string).split(',')[1]
          sendText(JSON.stringify({ type: 'video_frame', data: base64 }))
        }
        reader.readAsDataURL(blob)
      }, 'image/jpeg', 0.6)
    }, 1000)
    return () => clearInterval(interval)
  }, [isRecording, cameraReady, sendText])


  const handleStart = async () => {
    setIsLoading(true); setError(null)
    try {
      const { session_id } = await sessionService.startSession()
      setSessionId(session_id)
      setWsUrl(`${WS_BASE}/ws/session/${session_id}?token=${idToken}`)
      await startMic()
      setIsRecording(true)
      addTranscript('assistant', 'Session started. I am ready to assist. Speak your observations.')
    } catch {
      setError('Failed to start session. Please try again.')
    } finally {
      setIsLoading(false)
    }
  }

  const handleCapture = async () => {
    if (!sessionId || !cameraRef.current || !cameraReady) return
    const canvas = document.createElement('canvas')
    canvas.width = cameraRef.current.videoWidth
    canvas.height = cameraRef.current.videoHeight
    canvas.getContext('2d')?.drawImage(cameraRef.current, 0, 0)
    canvas.toBlob(async (blob) => {
      if (!blob) return
      try {
        await attachmentService.uploadPhoto(sessionId, blob)
        addTranscript('user', '[Photo captured]')
      } catch { setError('Failed to upload photo.') }
    }, 'image/jpeg', 0.85)
  }

  const handleEnd = async () => {
    if (!sessionId) return
    setIsLoading(true)
    try {
      stopMic()
      setWsUrl(null)
      await sessionService.endSession(sessionId)
      navigate(`/sessions/${sessionId}`)
    } catch {
      setError('Failed to end session.')
      setIsLoading(false)
    }
  }

  return (
    <div className="flex flex-col h-[calc(100vh-64px)] bg-background overflow-hidden">
      <div className="flex-[3] relative bg-black overflow-hidden border-b border-border">
        <CameraPreview cameraRef={cameraRef} isRecording={isRecording} isClient={true} />
        {error && (
          <div className="absolute inset-0 flex items-center justify-center bg-black/80 z-40">
            <div className="bg-destructive/10 border border-destructive rounded-lg p-4 max-w-sm mx-4">
              <div className="flex items-start gap-3">
                <SafeIcon name="AlertCircle" size={20} className="text-white flex-shrink-0 mt-0.5" />
                <div>
                  <h3 className="font-semibold text-white mb-1">Session Error</h3>
                  <p className="text-sm text-white/90">{error}</p>
                  <button className="text-xs text-white/70 mt-2 underline" onClick={() => setError(null)}>Dismiss</button>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>

      <div className="flex-[2] flex flex-col bg-card min-h-[200px] border-b border-border overflow-hidden">
        <div className="px-4 py-2 bg-muted/30 border-b border-border flex items-center justify-between">
          <div className="flex items-center gap-2">
            <SafeIcon name="Mic" size={14} className={isRecording ? 'text-primary animate-pulse' : 'text-muted-foreground'} />
            <span className="text-xs font-bold uppercase tracking-wider text-muted-foreground">Session Transcript</span>
          </div>
          {isRecording && (
            <div className="flex items-center gap-1.5">
              <div className="w-1.5 h-1.5 rounded-full bg-success animate-pulse" />
              <span className="text-[10px] font-medium text-success uppercase tracking-tighter">Live Analysis Active</span>
            </div>
          )}
        </div>
        <div className="flex-1 overflow-hidden relative">
          <LiveTranscript transcript={transcript} isRecording={isRecording} />
        </div>
        {!isRecording && transcript.length === 0 && (
          <div className="px-4 pb-3">
            <SampleScript type="clinical" />
          </div>
        )}
      </div>

      <SessionControls isRecording={isRecording} isLoading={isLoading} onStart={handleStart} onCapture={handleCapture} onEnd={handleEnd} isClient={true} />
    </div>
  )
}
