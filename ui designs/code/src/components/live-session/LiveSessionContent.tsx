
'use client'

import { useState, useEffect, useRef } from 'react'
import { Button } from '@/components/ui/button'
import SafeIcon from '@/components/common/SafeIcon'
import CameraPreview from './CameraPreview'
import SessionControls from './SessionControls'
import LiveTranscript from './LiveTranscript'
import type { TranscriptEntry } from '@/data/session'

interface LiveSessionState {
  sessionId: string | null
  isRecording: boolean
  transcript: TranscriptEntry[]
  isLoading: boolean
  error: string | null
}

const MOCK_TRANSCRIPT: TranscriptEntry[] = [
  {
    role: 'user',
    content: 'Patient presents with acute chest pain, onset 2 hours ago.',
    timestamp: '14:32:15',
  },
  {
    role: 'assistant',
    content: 'Noted. Initiating cardiac assessment protocol. Please capture a photo of the ECG monitor.',
    timestamp: '14:32:22',
  },
  {
    role: 'user',
    content: 'ECG shows normal sinus rhythm. Troponin levels pending.',
    timestamp: '14:33:05',
  },
]

export default function LiveSessionContent() {
  const [isClient, setIsClient] = useState(true)
  const [sessionState, setSessionState] = useState<LiveSessionState>({
    sessionId: null,
    isRecording: false,
    transcript: MOCK_TRANSCRIPT,
    isLoading: false,
    error: null,
  })

  const cameraRef = useRef<HTMLVideoElement>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const wsRef = useRef<WebSocket | null>(null)

  // Initialize on mount
  useEffect(() => {
    setIsClient(false)

    // Request camera and microphone permissions
    const initializeMedia = async () => {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: { facingMode: 'environment' },
          audio: true,
        })
        streamRef.current = stream
        if (cameraRef.current) {
          cameraRef.current.srcObject = stream
        }
      } catch (err) {
        console.error('Media access error:', err)
        setSessionState(prev => ({
          ...prev,
          error: 'Unable to access camera or microphone. Please check permissions.',
        }))
      }
    }

    initializeMedia()

    // Trigger client state update after a tick
    const timer = requestAnimationFrame(() => {
      setIsClient(true)
    })

    return () => {
      cancelAnimationFrame(timer)
      if (streamRef.current) {
        streamRef.current.getTracks().forEach(track => track.stop())
      }
    }
  }, [])

  const handleStartSession = async () => {
    setSessionState(prev => ({ ...prev, isLoading: true, error: null }))

    try {
      // In production: POST /api/sessions/start
      const sessionId = `session-${Date.now()}`
      setSessionState(prev => ({
        ...prev,
        sessionId,
        isRecording: true,
        isLoading: false,
      }))

      // In production: Open WebSocket connection
      // wsRef.current = new WebSocket(`wss://api.minerva.health/ws/${sessionId}`)
    } catch (err) {
      setSessionState(prev => ({
        ...prev,
        isLoading: false,
        error: 'Failed to start session. Please try again.',
      }))
    }
  }

  const handleCapturePhoto = async () => {
    if (!cameraRef.current) return

    try {
      const canvas = document.createElement('canvas')
      canvas.width = cameraRef.current.videoWidth
      canvas.height = cameraRef.current.videoHeight
      const ctx = canvas.getContext('2d')
      if (ctx) {
        ctx.drawImage(cameraRef.current, 0, 0)
        const imageData = canvas.toDataURL('image/jpeg')

        // In production: POST /api/sessions/{sessionId}/attachments
        console.log('Photo captured:', imageData.substring(0, 50) + '...')

        // Add to transcript
        setSessionState(prev => ({
          ...prev,
          transcript: [
            ...prev.transcript,
            {
              role: 'user',
              content: '[Photo captured]',
              timestamp: new Date().toLocaleTimeString('en-US', {
                hour: '2-digit',
                minute: '2-digit',
                second: '2-digit',
              }),
            },
          ],
        }))
      }
    } catch (err) {
      console.error('Photo capture error:', err)
      setSessionState(prev => ({
        ...prev,
        error: 'Failed to capture photo.',
      }))
    }
  }

  const handleEndSession = async () => {
    if (!sessionState.sessionId) return

    setSessionState(prev => ({ ...prev, isLoading: true }))

    try {
      // In production: POST /api/sessions/{sessionId}/end
      if (wsRef.current) {
        wsRef.current.close()
      }

      // Redirect to session detail
      window.location.href = `./session-detail.html?id=${sessionState.sessionId}`
    } catch (err) {
      setSessionState(prev => ({
        ...prev,
        isLoading: false,
        error: 'Failed to end session. Please try again.',
      }))
    }
  }

return (
    <div className="flex flex-col h-[calc(100vh-64px)] bg-background overflow-hidden">
      {/* Camera Preview Section */}
      <div className="flex-[3] relative bg-black overflow-hidden border-b border-border">
        <CameraPreview
          cameraRef={cameraRef}
          isRecording={sessionState.isRecording}
          isClient={isClient}
        />

        {/* Error Message Overlay */}
        {sessionState.error && (
          <div className="absolute inset-0 flex items-center justify-center bg-black/80 z-40">
            <div className="bg-destructive/10 border border-destructive rounded-lg p-4 max-w-sm mx-4">
              <div className="flex items-start gap-3">
                <SafeIcon name="AlertCircle" size={20} className="text-white flex-shrink-0 mt-0.5" />
                <div>
                  <h3 className="font-semibold text-white mb-1">Clinical Session Error</h3>
                  <p className="text-sm text-white/90">{sessionState.error}</p>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Live Transcript Panel */}
      <div className="flex-[2] flex flex-col bg-card min-h-[200px] border-b border-border overflow-hidden">
        <div className="px-4 py-2 bg-muted/30 border-b border-border flex items-center justify-between">
          <div className="flex items-center gap-2">
            <SafeIcon name="Mic" size={14} className={sessionState.isRecording ? "text-primary animate-pulse" : "text-muted-foreground"} />
            <span className="text-xs font-bold uppercase tracking-wider text-muted-foreground">Session Transcript</span>
          </div>
          {sessionState.isRecording && (
            <div className="flex items-center gap-1.5">
              <div className="w-1.5 h-1.5 rounded-full bg-success animate-pulse" />
              <span className="text-[10px] font-medium text-success uppercase tracking-tighter">Live Analysis Active</span>
            </div>
          )}
        </div>
        <div className="flex-1 overflow-hidden relative">
          <LiveTranscript
            transcript={sessionState.transcript}
            isClient={isClient}
          />
        </div>
      </div>

      {/* Session Controls - Bottom Bar */}
      <SessionControls
        isRecording={sessionState.isRecording}
        isLoading={sessionState.isLoading}
        onStart={handleStartSession}
        onCapture={handleCapturePhoto}
        onEnd={handleEndSession}
        isClient={isClient}
      />
    </div>
  )
}
