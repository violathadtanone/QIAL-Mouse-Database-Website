import { render, screen, within } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { Database } from './Database'

const { useResearchCatalogMock } = vi.hoisted(() => ({
  useResearchCatalogMock: vi.fn(),
}))

vi.mock('../data/researchCatalog', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../data/researchCatalog')>()),
  useResearchCatalog: useResearchCatalogMock,
}))

const catalog = {
  animals: [
    {
      animal_id: 'M1',
      genotype: 'APOE44',
      sex: 'F',
      diet: 'Control',
      lifestyle: 'Sedentary',
    },
    {
      animal_id: 'M2',
      genotype: 'APOE33',
      sex: 'M',
      diet: 'HFD',
      lifestyle: 'Exercise',
    },
  ],
  images: [],
  memberships: [{ animal_id: 'M1', study_id: 's1' }],
  studies: [{ study_id: 's1', study_name: 'Cardiovascular' }],
}

describe('Database Animal Explorer', () => {
  beforeEach(() => {
    useResearchCatalogMock.mockReturnValue({
      isPending: false,
      isError: false,
      data: catalog,
      refetch: vi.fn(),
    })
  })

  it('aligns recorded studies, MRI availability, and record actions with their headers', () => {
    render(
      <MemoryRouter initialEntries={['/database']}>
        <Routes>
          <Route path="/database" element={<Database />} />
        </Routes>
      </MemoryRouter>,
    )

    const table = screen.getByRole('table')
    const headings = within(table)
      .getAllByRole('columnheader')
      .map((heading) => heading.textContent)
    expect(headings).toEqual([
      'Animal ID',
      'Genotype',
      'Sex',
      'Diet',
      'Lifestyle',
      'Recorded studies',
      'MRI availability',
      'Record',
    ])

    const m1 = within(table).getByRole('row', { name: /M1 APOE44 F Control Sedentary/ })
    expect(within(m1).getAllByRole('cell').map((cell) => cell.textContent?.trim())).toEqual([
      'APOE44',
      'F',
      'Control',
      'Sedentary',
      'Cardiovascular',
      'MRI not available',
      'View record M1 →',
    ])

    const m2 = within(table).getByRole('row', { name: /M2 APOE33 M HFD Exercise/ })
    expect(within(m2).getAllByRole('cell').map((cell) => cell.textContent?.trim())).toEqual([
      'APOE33',
      'M',
      'HFD',
      'Exercise',
      'Not recorded',
      'MRI not available',
      'View record M2 →',
    ])
  })
})
