import { useEffect, useState, useCallback, type RefObject } from 'react'

export function useCameraStream(videoRef: RefObject<HTMLVideoElement>) {
  const [stream, setStream] = useState<MediaStream | null>(null)
  const [isReady, setIsReady] = useState(false)
  const [hasPermission, setHasPermission] = useState(true)

  useEffect(() => {
    let active = true
    navigator.mediaDevices.getUserMedia({ video: { facingMode: 'environment' }, audio: false })
      .then((s) => {
        if (!active) { s.getTracks().forEach(t => t.stop()); return }
        setStream(s)
        setHasPermission(true)
        if (videoRef.current) {
          videoRef.current.srcObject = s
          videoRef.current.onloadedmetadata = () => setIsReady(true)
        }
      })
      .catch(() => { if (active) setHasPermission(false) })
    return () => {
      active = false
      stream?.getTracks().forEach(t => t.stop())
    }
  }, [])

  const captureFrame = useCallback((): Blob | null => {
    if (!videoRef.current || !isReady) return null
    const canvas = document.createElement('canvas')
    canvas.width = videoRef.current.videoWidth
    canvas.height = videoRef.current.videoHeight
    canvas.getContext('2d')?.drawImage(videoRef.current, 0, 0)
    let result: Blob | null = null
    canvas.toBlob((b) => { result = b }, 'image/jpeg', 0.85)
    return result
  }, [isReady])

  return { stream, isReady, hasPermission, captureFrame }
}
