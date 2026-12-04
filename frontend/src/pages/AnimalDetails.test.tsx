import { fireEvent, render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AnimalDetails } from './AnimalDetails'
import type { ImageRecord } from '../types/research'

const { useResearchCatalogMock, animalCharacteristicsMock } = vi.hoisted(
  () => ({
    useResearchCatalogMock: vi.fn(),
    animalCharacteristicsMock: vi.fn(),
  }),
)

vi.mock('../data/researchCatalog', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../data/researchCatalog')>()),
  useResearchCatalog: useResearchCatalogMock,
}))

vi.mock('../data/animalMeasurements', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../data/animalMeasurements')>()),
  animalCharacteristics: animalCharacteristicsMock,
}))

vi.mock('../components/ImagingCard', () => ({
  ImagingCard: ({ image }: { image: ImageRecord }) => (
    <article data-testid="animal-mri-record">{image.image_id}</article>
  ),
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

    expect(
      await screen.findByRole('heading', { name: 'M1' }),
    ).toBeInTheDocument()
    expect(screen.getByText('MRI not available')).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'MRI Imaging' })).toHaveAttribute(
      'aria-selected',
      'true',
    )
    expect(
      screen.getByText('Associated research measurements'),
    ).not.toBeVisible()

    fireEvent.click(screen.getByRole('tab', { name: 'Research Data' }))
    expect(screen.getByText('Associated research measurements')).toBeVisible()
    expect(screen.getByText('Morris Water Maze (MWM)')).toBeVisible()
    expect(
      screen.getByText(
        'Spatial learning and memory — how mice learn and remember the location of a hidden platform.',
      ),
    ).toBeVisible()
    expect(
      screen.getByText(
        'Recognition memory — how mice distinguish familiar objects from unfamiliar ones.',
      ),
    ).toBeVisible()
    expect(screen.getByText('Fear Conditioning (FC)')).toBeVisible()
    expect(
      screen.getByText(
        'Associative learning and memory — responses to previously learned cues or environments.',
      ),
    ).toBeVisible()
    expect(screen.getByText('Regional Anatomical Measurements')).toBeVisible()
    expect(
      screen.getByText(
        'Quantitative measurements of individual brain regions.',
      ),
    ).toBeVisible()
    expect(
      screen.getByText('Additional recorded characteristics'),
    ).toBeInTheDocument()
  })

  it('opens the research tab from a direct research-data link', async () => {
    renderRecord('/animals/M1?view=research')

    expect(
      await screen.findByRole('heading', { name: 'M1' }),
    ).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'Research Data' })).toHaveAttribute(
      'aria-selected',
      'true',
    )
    expect(screen.getByText('Associated research measurements')).toBeVisible()
  })

  it('shows every associated MRI record, including duplicate source identifiers', async () => {
    const records: ImageRecord[] = [
      {
        image_id: 'image-1',
        animal_id: 'M1',
        img_source: 'N58361_fa',
        thumbnail_l: null,
        thumbnail_f: null,
        thumbnail_r: null,
        image_type: 'MRI',
        label: 'FA',
        vivo_status: 'InVivo',
        label_image: null,
        file_type: 'nii.gz',
        precomputed: true,
      },
      {
        image_id: 'image-2',
        animal_id: 'M1',
        img_source: 'N58361_fa',
        thumbnail_l: null,
        thumbnail_f: null,
        thumbnail_r: null,
        image_type: 'MRI',
        label: 'FA',
        vivo_status: 'InVivo',
        label_image: null,
        file_type: 'nii.gz',
        precomputed: false,
      },
      {
        image_id: 'image-3',
        animal_id: 'M1',
        img_source: 'outside-prototype',
        thumbnail_l: null,
        thumbnail_f: null,
        thumbnail_r: null,
        image_type: 'MRI',
        label: 'T1',
        vivo_status: 'ExVivo',
        label_image: null,
        file_type: 'nii.gz',
        precomputed: false,
      },
    ]
    useResearchCatalogMock.mockReturnValue({
      isPending: false,
      isError: false,
      data: { animals: [], images: records, memberships: [], studies: [] },
      refetch: vi.fn(),
    })

    renderRecord()

    expect(
      await screen.findByRole('heading', { name: '3 MRI acquisitions' }),
    ).toBeInTheDocument()
    expect(screen.getAllByTestId('animal-mri-record')).toHaveLength(3)
    for (const record of records) {
      expect(screen.getByText(record.image_id)).toBeInTheDocument()
    }
    expect(
      screen.queryByRole('link', { name: /Search all this animal’s imaging/ }),
    ).not.toBeInTheDocument()
    expect(
      screen.getByText('MRI available', { selector: 'p' }),
    ).toBeInTheDocument()
  })

  it('keeps records outside the interactive collection visible and labels their availability', async () => {
    const record: ImageRecord = {
      image_id: 'image-outside',
      animal_id: 'M1',
      img_source: 'outside-prototype',
      thumbnail_l: null,
      thumbnail_f: null,
      thumbnail_r: null,
      image_type: 'MRI',
      label: 'T1',
      vivo_status: 'ExVivo',
      label_image: null,
      file_type: 'nii.gz',
      precomputed: false,
    }
    useResearchCatalogMock.mockReturnValue({
      isPending: false,
      isError: false,
      data: { animals: [], images: [record], memberships: [], studies: [] },
      refetch: vi.fn(),
    })

    renderRecord()

    expect(await screen.findByText('image-outside')).toBeInTheDocument()
    expect(
      screen.getByText('MRI not included in the current prototype collection'),
    ).toBeInTheDocument()
  })
})
