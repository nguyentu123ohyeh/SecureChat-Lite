import { useEffect, useRef } from 'react'
import { isMuted } from '../services/chat'
import type { ChatEvent, ConversationPreference } from '../services/chat'

export function useNotificationSound(
  accountId: string,
  subscribe: (listener: (event: ChatEvent) => void) => () => void,
  preferences: Record<string, ConversationPreference> | null,
) {
  const currentPreferences = useRef(preferences)
  useEffect(() => { currentPreferences.current = preferences }, [preferences])
  useEffect(() => {
    let audio: AudioContext | undefined
    let last = 0
    const enabled = () => localStorage.getItem('securechat-notification-sound') === 'on'
    function enable(event: Event) {
      if (!event.isTrusted || !enabled() || typeof AudioContext === 'undefined') return
      audio ??= new AudioContext()
      if (audio.state === 'suspended') void audio.resume().catch(() => {})
    }
    const unsubscribe = subscribe(event => {
      const preferences = currentPreferences.current
      if (event.type !== 'message.new' || event.message.sender.id === accountId || !preferences
        || isMuted(preferences[event.conversation_id]) || !enabled() || audio?.state !== 'running'
        || document.visibilityState !== 'visible' || Date.now() - last < 650) return
      last = Date.now()
      const oscillator = audio.createOscillator()
      const volume = audio.createGain()
      const start = audio.currentTime
      oscillator.frequency.setValueAtTime(620, start)
      oscillator.frequency.linearRampToValueAtTime(810, start + 0.08)
      volume.gain.setValueAtTime(0.001, start)
      volume.gain.exponentialRampToValueAtTime(0.07, start + 0.018)
      volume.gain.exponentialRampToValueAtTime(0.001, start + 0.15)
      oscillator.connect(volume).connect(audio.destination)
      oscillator.start()
      oscillator.stop(start + 0.16)
      oscillator.onended = () => { oscillator.disconnect(); volume.disconnect() }
    })
    document.addEventListener('pointerup', enable)
    document.addEventListener('keydown', enable)
    return () => {
      unsubscribe()
      document.removeEventListener('pointerup', enable)
      document.removeEventListener('keydown', enable)
      if (audio) void audio.close().catch(() => {})
    }
  }, [accountId, subscribe])
}
