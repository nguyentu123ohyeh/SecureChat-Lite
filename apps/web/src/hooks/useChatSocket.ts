import { useCallback, useEffect, useRef, useState } from 'react'
import { socketUrl } from '../services/chat'
import type { ChatEvent } from '../services/chat'

type Listener = (event: ChatEvent) => void

export function useChatSocket(onRefresh: () => void) {
  const socket = useRef<WebSocket | null>(null)
  const listeners = useRef(new Set<Listener>())
  const [version, setVersion] = useState(0)
  const [connected, setConnected] = useState(false)
  const [offline, setOffline] = useState(!navigator.onLine)

  useEffect(() => {
    let stopped = false
    let delay = 300
    let retry: number | undefined
    let watchdog: number | undefined
    let heartbeat: number | undefined
    let pingAt = 0

    function clearConnectionTimers() {
      window.clearTimeout(watchdog)
      window.clearInterval(heartbeat)
      pingAt = 0
    }

    function connect() {
      if (stopped || !navigator.onLine || socket.current) return
      const connection = new WebSocket(socketUrl())
      socket.current = connection
      watchdog = window.setTimeout(() => restart(), 8000)
      connection.onopen = () => {
        if (stopped || socket.current !== connection) return
        clearConnectionTimers()
        delay = 300
        setOffline(false)
        setConnected(true)
        setVersion(value => value + 1)
        onRefresh()
        heartbeat = window.setInterval(() => {
          if (connection.readyState !== WebSocket.OPEN) return
          if (pingAt) { restart(); return }
          pingAt = Date.now()
          connection.send('{"type":"ping"}')
        }, 10000)
      }
      connection.onmessage = event => {
        if (stopped || socket.current !== connection) return
        let update: ChatEvent
        try {
          update = JSON.parse(event.data) as ChatEvent
        } catch {
          return
        }
        if (!update || typeof update.type !== 'string') return
        if ((update as { type: string }).type === 'pong') { pingAt = 0; return }
        if (update.type !== 'conversations.invalidated' && update.type !== 'login.notice'
          && (!('conversation_id' in update) || typeof update.conversation_id !== 'string')) return
        if (update.type === 'conversation.updated' || update.type === 'profile.updated' || update.type === 'conversations.invalidated' || update.type === 'message.changed'
          || update.type.startsWith('group.')) onRefresh()
        for (const listener of listeners.current) listener(update)
      }
      connection.onclose = () => {
        if (stopped || socket.current !== connection) return
        socket.current = null
        clearConnectionTimers()
        setConnected(false)
        if (navigator.onLine) retry = window.setTimeout(connect, delay)
        delay = Math.min(delay * 2, 8000)
      }
    }

    function drop() {
      window.clearTimeout(retry)
      clearConnectionTimers()
      const connection = socket.current
      socket.current = null
      connection?.close()
      setConnected(false)
    }

    function networkLost() { setOffline(true); drop() }
    function networkRestored() { setOffline(false); drop(); delay = 300; connect() }
    function restart() { drop(); retry = window.setTimeout(connect, delay); delay = Math.min(delay * 2, 8000) }
    let hidden = 0
    function resume(event: Event) {
      if (document.visibilityState === 'hidden') { hidden = Date.now(); return }
      const reconnect = (event as PageTransitionEvent).persisted || (hidden !== 0 && Date.now() - hidden > 10000)
      if (navigator.onLine && (reconnect || !socket.current)) {
        networkRestored()
      } else if (hidden) {
        onRefresh()
      }
      hidden = 0
    }
    window.addEventListener('offline', networkLost)
    window.addEventListener('online', networkRestored)
    window.addEventListener('pageshow', resume)
    document.addEventListener('visibilitychange', resume)

    connect()
    return () => {
      stopped = true
      window.removeEventListener('offline', networkLost)
      window.removeEventListener('online', networkRestored)
      window.removeEventListener('pageshow', resume)
      document.removeEventListener('visibilitychange', resume)
      window.clearTimeout(retry)
      clearConnectionTimers()
      socket.current?.close()
      socket.current = null
    }
  }, [onRefresh])

  const subscribe = useCallback((listener: Listener) => {
    listeners.current.add(listener)
    return () => { listeners.current.delete(listener) }
  }, [])

  const sendTyping = useCallback((type: 'typing.start' | 'typing.stop', id: string) => {
    const current = socket.current
    if (current?.readyState === WebSocket.OPEN) {
      current.send(JSON.stringify({ type, conversation_id: id }))
    }
  }, [])

  return { connected, offline, version, subscribe, sendTyping }
}
