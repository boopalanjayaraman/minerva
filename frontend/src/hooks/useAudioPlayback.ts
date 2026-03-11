import { useRef, useCallback } from 'react'

export function useAudioPlayback() {
  const ctxRef = useRef<AudioContext | null>(null)
  const queueRef = useRef<ArrayBuffer[]>([])
  const playingRef = useRef(false)

  const getCtx = () => {
    if (!ctxRef.current) ctxRef.current = new AudioContext({ sampleRate: 16000 })
    return ctxRef.current
  }

  const playNext = useCallback(async () => {
    if (playingRef.current || queueRef.current.length === 0) return
    playingRef.current = true
    const buf = queueRef.current.shift()!
    const ctx = getCtx()
    try {
      const audio = await ctx.decodeAudioData(buf)
      const source = ctx.createBufferSource()
      source.buffer = audio
      source.connect(ctx.destination)
      source.onended = () => { playingRef.current = false; playNext() }
      source.start()
    } catch {
      playingRef.current = false
      playNext()
    }
  }, [])

  const enqueue = useCallback((data: ArrayBuffer) => {
    queueRef.current.push(data.slice(0))
    playNext()
  }, [playNext])

  return { enqueue }
}
