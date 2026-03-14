import { useRef, useCallback } from 'react'

// Gemini Live outputs raw PCM: 16-bit signed, little-endian, mono, 24 kHz
const GEMINI_SAMPLE_RATE = 24000

export function useAudioPlayback() {
  const ctxRef = useRef<AudioContext | null>(null)
  const nextStartRef = useRef(0)   // schedule audio back-to-back without gaps
  const sourcesRef = useRef<AudioBufferSourceNode[]>([])  // track scheduled sources for flushing

  const getCtx = () => {
    if (!ctxRef.current || ctxRef.current.state === 'closed') {
      ctxRef.current = new AudioContext({ sampleRate: GEMINI_SAMPLE_RATE })
    }
    return ctxRef.current
  }

  const enqueue = useCallback((data: ArrayBuffer) => {
    const ctx = getCtx()

    // Convert raw Int16 PCM → Float32 [-1, 1]
    const pcm = new Int16Array(data)
    const float32 = new Float32Array(pcm.length)
    for (let i = 0; i < pcm.length; i++) {
      float32[i] = pcm[i] / 32768.0
    }

    const audioBuffer = ctx.createBuffer(1, float32.length, GEMINI_SAMPLE_RATE)
    audioBuffer.copyToChannel(float32, 0)

    const source = ctx.createBufferSource()
    source.buffer = audioBuffer
    source.connect(ctx.destination)

    // Schedule seamlessly after the previous chunk
    const startAt = Math.max(ctx.currentTime, nextStartRef.current)
    source.start(startAt)
    nextStartRef.current = startAt + audioBuffer.duration

    // Track source for potential flush
    source.onended = () => {
      sourcesRef.current = sourcesRef.current.filter(s => s !== source)
    }
    sourcesRef.current.push(source)
  }, [])

  // Immediately stop all scheduled/playing audio (called on interruption)
  const flush = useCallback(() => {
    for (const source of sourcesRef.current) {
      try { source.stop() } catch { /* already stopped */ }
    }
    sourcesRef.current = []
    nextStartRef.current = 0
  }, [])

  return { enqueue, flush }
}
