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

function renderRecord() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={['/animals/M1']}>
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
    expect(screen.getByText('Morris water maze')).toBeInTheDocument()
    expect(screen.getByText('Additional recorded characteristics')).toBeInTheDocument()
  })
})
