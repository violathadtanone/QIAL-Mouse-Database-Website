import { useQuery } from '@tanstack/react-query'

export type AnalysisRow = Record<string, unknown>

export interface AnalysisSummary {
  generatedAt: string
  population: Record<string, number>
  charts: Record<string, AnalysisRow[]>
  quality: {
    missing_values: AnalysisRow[]
    relationship_integrity: AnalysisRow[]
    duplicate_references: AnalysisRow[]
    missing_field_count: number
    invalid_field_count: number
    orphan_relationship_count: number
    duplicate_reference_count: number
  }
  manifest: { limitations: string[] }
  imaging: {
    prototypeSourceCount: number
    cloudMetadata: AnalysisRow[]
    voxelInspections: AnalysisRow[]
    limitations: string[]
  }
  pca: AnalysisRow & {
    available?: boolean
    reason?: string
    observationUnit?: string
    animalCount?: number
    featureCount?: number
    anatomicalType?: string
    explainedVarianceRatio?: number[]
    scores?: AnalysisRow[]
    limitations?: string[]
    duplicateMeasurementRowsAveraged?: number
    imputation?: string
    standardization?: string
  }
}

export interface GraphRecord extends AnalysisRow {
  animal_id: string
  recorded_study_memberships: string[] | null
}

export interface GraphDataset {
  generatedAt: string
  observationUnit: string
  categories: { key: string; label: string }[]
  numericVariables: { key: string; label: string; unit: string }[]
  rows: GraphRecord[]
  limitations: string[]
}

export interface WorkbenchQuery {
  id: string
  title: string
  sql: string
  resultRowCount: number
  resultTruncated: boolean
  resultRows: AnalysisRow[]
  minimumCountField: string
  searchParameter: { name: string; type: 'text' }
  minimumCountParameter: { name: string; type: 'number' }
}

export interface WorkbenchDataset {
  generatedAt: string
  executionMode: string
  parameterNote: string
  queries: WorkbenchQuery[]
}

async function loadJson<T>(filename: string): Promise<T> {
  const response = await fetch(`${import.meta.env.BASE_URL}data/analysis/${filename}`)
  if (!response.ok) throw new Error(`Could not load generated analysis data (${response.status}).`)
  return (await response.json()) as T
}

export function useAnalysisSummary() {
  return useQuery({
    queryKey: ['analysis-summary'],
    queryFn: () => loadJson<AnalysisSummary>('analysis_summary.json'),
  })
}

export function useGraphDataset() {
  return useQuery({
    queryKey: ['analysis-graph-data'],
    queryFn: () => loadJson<GraphDataset>('graph_data.json'),
  })
}

export function useWorkbenchDataset() {
  return useQuery({
    queryKey: ['analysis-query-workbench'],
    queryFn: () => loadJson<WorkbenchDataset>('query_workbench.json'),
  })
}
