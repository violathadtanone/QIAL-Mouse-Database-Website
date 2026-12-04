import { fireEvent, render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AnimalDetails } from './AnimalDetails'

const { useResearchCatalogMock, animalCharacteristicsMock } = vi.hoisted(() => ({
  useResearchCatalogMock: vi.fn(),
  animalCharacteristicsMock: vi.fn(),
}))

vi.mock('../data/researchCatalog', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../data/researchCatalog')>()),
  useResearchCatalog: useResearchCatalogMock,
}))

vi.mock('../data/animalMeasurements', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../data/animalMeasurements')>()),
  animalCharacteristics: animalCharacteristicsMock,
}))

function renderRecord(initialEntry = '/animals/M1') {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[initialEntry]}>
        <Routes>
          <Route path="/animals/:animalId" element={<AnimalDetails />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('Animal detail views', () => {
  beforeEach(() => {
    animalCharacteristicsMock.mockResolvedValue({
      animal_id: 'M1',
      genotype: 'APOE44',
      sex: 'F',
      diet: 'Control',
      lifestyle: 'Sedentary',
      age: '12 months',
    })
    useResearchCatalogMock.mockReturnValue({
      isPending: false,
      isError: false,
      data: { animals: [], images: [], memberships: [], studies: [] },
      refetch: vi.fn(),
    })
  })

  it('opens on MRI Imaging and loads the research panels only when selected', async () => {
    renderRecord()

    expect(await screen.findByRole('heading', { name: 'M1' })).toBeInTheDocument()
    expect(screen.getByText('MRI not available')).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'MRI Imaging' })).toHaveAttribute(
      'aria-selected',
      'true',
    )
    expect(screen.getByText('Associated research measurements')).not.toBeVisible()

    fireEvent.click(screen.getByRole('tab', { name: 'Research Data' }))
    expect(screen.getByText('Associated research measurements')).toBeVisible()
    expect(screen.getByText('Morris Water Maze (MWM)')).toBeVisible()
    expect(screen.getByText(
      'Spatial learning and memory — how mice learn and remember the location of a hidden platform.',
    )).toBeVisible()
    expect(screen.getByText(
      'Recognition memory — how mice distinguish familiar objects from unfamiliar ones.',
    )).toBeVisible()
    expect(screen.getByText('Fear Conditioning (FC)')).toBeVisible()
    expect(screen.getByText(
      'Associative learning and memory — responses to previously learned cues or environments.',
    )).toBeVisible()
    expect(screen.getByText('Regional Anatomical Measurements')).toBeVisible()
    expect(screen.getByText(
      'Quantitative measurements of individual brain regions.',
    )).toBeVisible()
    expect(screen.getByText('Additional recorded characteristics')).toBeInTheDocument()
  })

  it('opens the research tab from a direct research-data link', async () => {
    renderRecord('/animals/M1?view=research')

    expect(await screen.findByRole('heading', { name: 'M1' })).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'Research Data' })).toHaveAttribute(
      'aria-selected',
      'true',
    )
    expect(screen.getByText('Associated research measurements')).toBeVisible()
  })
})
