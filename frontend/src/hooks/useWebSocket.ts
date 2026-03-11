import { useEffect, useRef, useState, useCallback } from 'react'

interface UseWebSocketReturn {
  sendBinary: (data: ArrayBuffer) => void
  sendText: (text: string) => void
  lastBinaryMessage: ArrayBuffer | null
  lastTextMessage: string | null
  isConnected: boolean
  disconnect: () => void
}

export function useWebSocket(url: string | null): UseWebSocketReturn {
  const wsRef = useRef<WebSocket | null>(null)
  const [isConnected, setIsConnected] = useState(false)
  const [lastBinaryMessage, setLastBinaryMessage] = useState<ArrayBuffer | null>(null)
  const [lastTextMessage, setLastTextMessage] = useState<string | null>(null)

  useEffect(() => {
    if (!url) return
    const ws = new WebSocket(url)
    ws.binaryType = 'arraybuffer'
    wsRef.current = ws

    ws.onopen = () => setIsConnected(true)
    ws.onclose = () => setIsConnected(false)
    ws.onerror = (e) => console.error('WebSocket error', e)
    ws.onmessage = (e) => {
      if (e.data instanceof ArrayBuffer) {
        setLastBinaryMessage(e.data)
      } else if (typeof e.data === 'string') {
        setLastTextMessage(e.data)
      }
    }

    return () => { ws.close(); wsRef.current = null }
  }, [url])

  const sendBinary = useCallback((data: ArrayBuffer) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) wsRef.current.send(data)
  }, [])

  const sendText = useCallback((text: string) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) wsRef.current.send(text)
  }, [])

  const disconnect = useCallback(() => { wsRef.current?.close() }, [])

  return { sendBinary, sendText, lastBinaryMessage, lastTextMessage, isConnected, disconnect }
}
