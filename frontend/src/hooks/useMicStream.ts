import { useRef, useState, useCallback } from 'react'

interface UseMicStreamOptions {
  onChunk: (pcm: ArrayBuffer) => void
}

export function useMicStream({ onChunk }: UseMicStreamOptions) {
  const [isCapturing, setIsCapturing] = useState(false)
  const contextRef = useRef<AudioContext | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const processorRef = useRef<ScriptProcessorNode | null>(null)

  const start = useCallback(async () => {
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        sampleRate: 16000,
        channelCount: 1,
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      },
    })
    streamRef.current = stream
    const ctx = new AudioContext({ sampleRate: 16000 })
    contextRef.current = ctx
    const source = ctx.createMediaStreamSource(stream)
    const processor = ctx.createScriptProcessor(1024, 1, 1)
    processorRef.current = processor

    processor.onaudioprocess = (e) => {
      const float32 = e.inputBuffer.getChannelData(0)
      const int16 = new Int16Array(float32.length)
      for (let i = 0; i < float32.length; i++) {
        int16[i] = Math.max(-32768, Math.min(32767, Math.round(float32[i] * 32767)))
      }
      onChunk(int16.buffer)
    }

    source.connect(processor)
    processor.connect(ctx.destination)
    setIsCapturing(true)
  }, [onChunk])

  const stop = useCallback(() => {
    processorRef.current?.disconnect()
    contextRef.current?.close()
    streamRef.current?.getTracks().forEach(t => t.stop())
    setIsCapturing(false)
  }, [])

  return { start, stop, isCapturing }
}
