import { useRef, useCallback } from 'react'

// Gemini Live outputs raw PCM: 16-bit signed, little-endian, mono, 24 kHz
const GEMINI_SAMPLE_RATE = 24000

export function useAudioPlayback() {
  const ctxRef = useRef<AudioContext | null>(null)
  const nextStartRef = useRef(0)   // schedule audio back-to-back without gaps
  const speakingUntilRef = useRef(0) // AudioContext time until which Gemini is considered speaking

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
    // Mark speaking until 300ms after the last scheduled chunk ends
    speakingUntilRef.current = nextStartRef.current + 0.3
  }, [])

  // Returns true while Gemini audio is playing (plus a 300ms tail for room acoustics)
  const isPlaying = useCallback(() => {
    const ctx = ctxRef.current
    if (!ctx) return false
    return ctx.currentTime < speakingUntilRef.current
  }, [])

  return { enqueue, isPlaying }
}
