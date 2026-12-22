import { useCallback, useEffect, useState } from 'react'
import { ApiError } from '../services/auth'
import { getOrganization, type Organization } from '../services/organization'
import type { ChatEvent } from '../services/chat'

export function useOrganization(version: number, subscribe: (listener: (event: ChatEvent) => void) => () => void,
  onAuthError: (error: unknown) => boolean) {
  const [catalog, setCatalog] = useState<Organization>({ folders: [], departments: [] })
  const [revision, setRevision] = useState(0)
  const [available, setAvailable] = useState(false)
  const [error, setError] = useState(false)
  const refresh = useCallback(() => setRevision(value => value + 1), [])

  useEffect(() => subscribe(event => {
    if (event.type === 'conversations.invalidated') refresh()
  }), [subscribe, refresh])

  useEffect(() => {
    const controller = new AbortController()
    getOrganization(controller.signal).then(value => {
      if (controller.signal.aborted) return
      setCatalog(value)
      setAvailable(true)
      setError(false)
    }, failure => {
      if (controller.signal.aborted || onAuthError(failure)) return
      if (failure instanceof ApiError && failure.status === 404) {
        setAvailable(false)
        setCatalog({ folders: [], departments: [] })
        return
      }
      setError(true)
    })
    return () => controller.abort()
  }, [version, revision, onAuthError])

  return { catalog, available, error, refresh }
}
