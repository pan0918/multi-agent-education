import { useCallback, useEffect, useRef, useState } from 'react'
import type { AgentEvent } from '../lib/types'

/**
 * WebSocket Hook -- 连接Agent系统的实时通信层。
 *
 * 面试要点：
 * - 自动重连策略（指数退避，最大重试次数）
 * - 心跳检测保持连接（30秒间隔ping）
 * - React useRef 保持 WebSocket 实例跨渲染稳定
 */
export function useWebSocket(learnerId: string) {
  const [events, setEvents] = useState<AgentEvent[]>([])
  const [connected, setConnected] = useState(false)
  const wsRef = useRef<WebSocket | null>(null)
  const retryRef = useRef(0)
  const heartbeatRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const seenEventIdsRef = useRef<Set<string>>(new Set())
  const maxRetries = 10

  const stopHeartbeat = () => {
    if (heartbeatRef.current) {
      clearInterval(heartbeatRef.current)
      heartbeatRef.current = null
    }
  }

  const startHeartbeat = () => {
    stopHeartbeat()
    heartbeatRef.current = setInterval(() => {
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify({ action: 'ping' }))
      }
    }, 30000) // 30秒心跳
  }

  const connect = useCallback(() => {
    // 超过最大重试次数停止重连
    if (retryRef.current >= maxRetries) {
      console.warn(`WebSocket: max retries (${maxRetries}) reached, giving up`)
      return
    }

    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const ws = new WebSocket(`${protocol}//${window.location.host}/ws/${learnerId}`)

    ws.onopen = () => {
      setConnected(true)
      retryRef.current = 0
      startHeartbeat()
    }

    ws.onmessage = (msg) => {
      try {
        const event: AgentEvent = JSON.parse(msg.data)
        // 忽略心跳响应
        if (event.event_type === 'pong') return
        if (event.id) {
          if (seenEventIdsRef.current.has(event.id)) return
          seenEventIdsRef.current.add(event.id)
        }
        setEvents((prev) => [...prev.slice(-99), event])
      } catch (e) {
        console.error('Failed to parse WebSocket message:', e)
      }
    }

    ws.onclose = () => {
      setConnected(false)
      stopHeartbeat()
      if (retryRef.current < maxRetries) {
        const delay = Math.min(1000 * 2 ** retryRef.current, 30000)
        retryRef.current++
        setTimeout(connect, delay)
      }
    }

    ws.onerror = () => ws.close()
    wsRef.current = ws
  }, [learnerId])

  useEffect(() => {
    connect()
    return () => {
      stopHeartbeat()
      wsRef.current?.close()
    }
  }, [connect])

  const send = useCallback((data: Record<string, unknown>) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(data))
    }
  }, [])

  const clearEvents = useCallback(() => {
    seenEventIdsRef.current.clear()
    setEvents([])
  }, [])

  return { events, connected, send, clearEvents }
}
