import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError } from '../services/auth'
import { listConversations, openDirect, searchPeople } from '../services/chat'
import type { Person } from '../services/chat'
import type { Conversation } from '../types/chat'
import { useChatSocket } from './useChatSocket'

export function useChat(query: string, onSessionExpired: () => void) {
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [people, setPeople] = useState<Person[]>([])
  const [searching, setSearching] = useState(false)
  const [searchError, setSearchError] = useState('')
  const [loadError, setLoadError] = useState('')
  const [loading, setLoading] = useState(true)
  const [revision, setRevision] = useState(0)
  const refreshTimer = useRef<number>(undefined)
  const refresh = useCallback(() => {
    if (refreshTimer.current !== undefined) return
    refreshTimer.current = window.setTimeout(() => {
      refreshTimer.current = undefined
      setRevision(value => value + 1)
    }, 90)
  }, [])
  useEffect(() => () => { window.clearTimeout(refreshTimer.current); refreshTimer.current = undefined }, [])
  const socket = useChatSocket(refresh)
  useEffect(() => socket.subscribe(event => {
    if (event.type === 'profile.updated') setPeople(current => current.map(person =>
      person.id === event.profile.id ? { ...person, ...event.profile } : person))
  }), [socket.subscribe])

  const handleAuthError = useCallback((error: unknown) => {
    if (error instanceof ApiError && error.status === 401) {
      onSessionExpired()
      return true
    }
    return false
  }, [onSessionExpired])

  useEffect(() => {
    const controller = new AbortController()
    listConversations(controller.signal).then(
      result => {
        if (controller.signal.aborted) return
        setConversations(result)
        setLoadError('')
        setLoading(false)
      },
      error => {
        if (controller.signal.aborted) return
        if (!handleAuthError(error)) setLoadError('Không thể tải danh sách hội thoại.')
        setLoading(false)
      },
    )
    return () => controller.abort()
  }, [revision, handleAuthError])

  useEffect(() => {
    setPeople([])
    setSearchError('')
    setSearching(Boolean(query))
    if (!query) return
    const controller = new AbortController()
    const timer = window.setTimeout(async () => {
      try {
        const result = await searchPeople(query, controller.signal)
        if (!controller.signal.aborted) setPeople(result)
      } catch (error) {
        if (!controller.signal.aborted && !handleAuthError(error)) {
          setSearchError('Không thể tìm tài khoản. Vui lòng thử lại.')
        }
      } finally {
        if (!controller.signal.aborted) setSearching(false)
      }
    }, 200)
    return () => {
      window.clearTimeout(timer)
      controller.abort()
    }
  }, [query, handleAuthError])

  function rememberConversation(result: Conversation) {
    setConversations(items => [result, ...items.filter(item => item.id !== result.id)])
    setRevision(value => value + 1)
    return result.id
  }

  async function startConversation(personId: string) {
    return rememberConversation(await openDirect(personId))
  }

  return {
    conversations, people, searching, searchError, loadError, loading,
    refresh, socket, handleAuthError, startConversation, rememberConversation,
  }
}
