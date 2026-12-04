import { fireEvent, render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { DataAnalysis } from './DataAnalysis'

const summary = {
  generatedAt: '2026-12-03T00:00:00Z',
  population: {
    animal_records: 2,
    image_records: 1,
    animals_with_mri_acquisitions: 1,
    study_membership_rows: 1,
  },
  charts: {
    animal_characteristics: [
      { genotype: 'APOE44', sex: 'F', diet: 'Control', lifestyle: 'Ex Vivo', animal_count: 1 },
      { genotype: 'Wild type', sex: 'M', diet: 'Control', lifestyle: 'Ex Vivo', animal_count: 1 },
    ],
    sex_diet_distribution: [{ sex: 'F', diet: 'Control', animal_count: 1 }],
    study_memberships: [{ study_name: 'Recorded cohort', animal_count: 1, orphan_membership_row_count: 0 }],
    imaging_coverage_by_genotype: [{ genotype: 'APOE44', animal_count: 1, animals_with_mri_acquisitions: 1 }],
    imaging_types: [{ record_role: 'MRI acquisition', image_label: 'T1', image_record_count: 1, animal_count: 1 }],
    mwm_by_stage_test_trial: [],
    nor_by_stage_trial: [],
    fc_by_component_trial: [],
    regional_anatomy: [],
  },
  quality: {
    missing_values: [],
    relationship_integrity: [],
    duplicate_references: [],
    missing_field_count: 0,
    invalid_field_count: 0,
    orphan_relationship_count: 0,
    duplicate_reference_count: 0,
  },
  manifest: { limitations: ['Recorded associations only.'] },
  imaging: { prototypeSourceCount: 1, cloudMetadata: [], voxelInspections: [], limitations: [] },
  pca: {
    available: true,
    observationUnit: 'One row per animal, with regional measurements keyed by brain region and hemisphere.',
    anatomicalType: 'Ex Vivo',
    animalCount: 2,
    featureCount: 3,
    explainedVarianceRatio: [0.39880359217867, 0.13028517086786548],
    duplicateMeasurementRowsAveraged: 1,
    imputation: 'Median imputation after selecting features with at least 80% coverage; 0 values imputed.',
    standardization: 'Features centered and scaled to unit variance.',
    scores: [
      { animal_id: 'M1', pc1: -1.2, pc2: 0.3, genotype: 'APOE44' },
      { animal_id: 'M2', pc1: 1.2, pc2: -0.3, genotype: 'Wild type' },
    ],
    limitations: ['This is exploratory and does not establish diagnosis or causation.'],
  },
}

const graphData = {
  generatedAt: '2026-12-03T00:00:00Z',
  observationUnit: 'one row per animal',
  categories: [
    { key: 'genotype_display', label: 'Genotype' },
    { key: 'sex_display', label: 'Sex' },
    { key: 'diet_display', label: 'Diet' },
    { key: 'lifestyle_display', label: 'Lifestyle' },
  ],
  numericVariables: [
    { key: 'mwm_observation_count', label: 'MWM observations', unit: 'observations' },
  ],
  rows: [
    { animal_id: 'M1', genotype_display: 'APOE44', sex_display: 'F', diet_display: 'Control', lifestyle_display: 'Ex Vivo', recorded_study_memberships: ['Recorded cohort'], mwm_observation_count: 3 },
    { animal_id: 'M2', genotype_display: 'Wild type', sex_display: 'M', diet_display: 'Control', lifestyle_display: 'Ex Vivo', recorded_study_memberships: [], mwm_observation_count: 0 },
  ],
  limitations: ['One row per animal.'],
}

function renderDashboard() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(<QueryClientProvider client={client}><MemoryRouter><DataAnalysis /></MemoryRouter></QueryClientProvider>)
}

afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

describe('data analysis and Graph Maker', () => {
  it('renders generated summaries and exports only the filtered animal cohort', async () => {
    vi.stubGlobal('fetch', vi.fn().mockImplementation((url: string) => Promise.resolve({
      ok: true,
      json: async () => url.endsWith('analysis_summary.json') ? summary : graphData,
    })))
    const exported: Blob[] = []
    const createObjectURL = vi.fn((blob: Blob) => {
      exported.push(blob)
      return 'blob:qial-analysis'
    })
    const view = renderDashboard()

    expect(await screen.findByRole('heading', { name: 'Data Visualization' })).toBeInTheDocument()
    expect(await screen.findByRole('heading', { name: 'Notes' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Machine Learning — Principal Component Analysis' })).toBeInTheDocument()
    expect(screen.getByText('Principal Component Analysis (PCA) combines many anatomical measurements into a smaller number of summary dimensions, making it easier to explore similarities and differences between mice.')).toBeInTheDocument()
    expect(screen.getByText('39.88%')).toBeInTheDocument()
    expect(screen.getByText('13.03%')).toBeInTheDocument()
    expect(screen.getByText('52.91%')).toBeInTheDocument()
    expect(screen.getByRole('img', { name: 'Exploratory principal component scores, colored by recorded genotype' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Patterns of Regional Brain Anatomy Across Mouse Genotypes' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'What are we exploring?' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'How to read the graph' })).toBeInTheDocument()
    expect(view.container.querySelectorAll('.analysis-scatter-tick text')).toHaveLength(10)
    expect(view.container.querySelector('.pca-chart-frame .pca-legend')).toBeInTheDocument()
    expect(view.container.querySelectorAll('.analysis-scatter circle')).toHaveLength(2)
    const genotypeColors = [...view.container.querySelectorAll('.analysis-legend i')]
      .map(item => item.getAttribute('style'))
    expect(new Set(genotypeColors).size).toBe(2)
    expect(screen.getByText(/PCA observation unit: One row per animal/)).toBeInTheDocument()
    expect(screen.getByText(/PCA feature processing: Features centered and scaled to unit variance/)).toBeInTheDocument()
    expect(screen.queryByText('RESEARCH CONTEXT')).not.toBeInTheDocument()
    expect(screen.getByText(/Analysis last updated:/)).toBeInTheDocument()
    expect(screen.queryByText('Snapshot and analysis limitations')).not.toBeInTheDocument()
    expect(await screen.findByRole('heading', { name: 'Genotype distribution' })).toBeInTheDocument()
    fireEvent.change(screen.getByRole('combobox', { name: 'Plot type' }), { target: { value: 'distribution' } })
    fireEvent.change(screen.getByRole('combobox', { name: 'X variable' }), { target: { value: 'mwm_observation_count' } })
    expect(screen.getByText('Animal count by MWM observations bin')).toBeInTheDocument()

    fireEvent.change(screen.getByRole('combobox', { name: 'Genotype' }), { target: { value: 'APOE44' } })
    vi.stubGlobal('URL', { createObjectURL, revokeObjectURL: vi.fn() })
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    fireEvent.click(screen.getByRole('button', { name: /Export filtered CSV \(1\)/ }))

    expect(createObjectURL).toHaveBeenCalledOnce()
    expect(click).toHaveBeenCalledOnce()
    const exportedText = await exported[0].text()
    expect(exportedText).toContain('M1')
    expect(exportedText).not.toContain('M2')
  })
})
