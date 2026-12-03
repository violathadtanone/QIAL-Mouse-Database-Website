import type { ImageRecord } from './research'

export interface ChatTurn {
  role: 'user' | 'assistant'
  content: string
}

export interface AssistantStudy {
  study_id?: string
  study_name?: string
  [key: string]: unknown
}

export interface AssistantAnimalCard {
  animal_id: string
  genotype?: string | null
  sex?: string | null
  diet?: string | null
  lifestyle?: string | null
  studies?: AssistantStudy[]
  measurement_counts?: Record<string, number>
  mri_status:
    | 'selected_collection'
    | 'outside_selected_collection'
    | 'not_recorded'
    | 'preview_metadata_unavailable'
  selected_mri?: ImageRecord[]
  related_images?: ImageRecord[]
  source_id: string
}

export interface AssistantTableResult {
  table: string
  columns: string[]
  rows: Record<string, unknown>[]
  row_count?: number | null
  truncated?: boolean
  note?: string | null
}

export interface AssistantSource {
  kind: 'neo4j' | 'supabase' | 'analysis_artifact' | 'document'
  source_id: string
  label: string
}

export interface AssistantResponse {
  answer: string
  conversation_id: string
  active_filters?: Record<string, unknown>
  animal_cards?: AssistantAnimalCard[]
  table_results?: AssistantTableResult[]
  sources?: AssistantSource[]
  warnings?: string[]
}

export interface AssistantMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  response?: AssistantResponse
  isError?: boolean
}
