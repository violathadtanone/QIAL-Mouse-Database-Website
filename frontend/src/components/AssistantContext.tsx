import { createContext, useContext } from 'react'

export type OpenAssistant = (trigger?: HTMLElement) => void

export const AssistantContext = createContext<OpenAssistant | null>(null)

export function useOpenAssistant(): OpenAssistant {
  const openAssistant = useContext(AssistantContext)
  if (!openAssistant) {
    throw new Error('The assistant action must be used inside the site layout.')
  }
  return openAssistant
}
