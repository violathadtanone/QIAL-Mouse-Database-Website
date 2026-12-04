import { fireEvent, render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AnimalMeasurements } from './AnimalMeasurements'

const { animalMeasurementsMock } = vi.hoisted(() => ({
  animalMeasurementsMock: vi.fn(),
}))

vi.mock('../data/animalMeasurements', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../data/animalMeasurements')>()),
  animalMeasurements: animalMeasurementsMock,
}))

describe('AnimalMeasurements empty sections', () => {
  beforeEach(() => {
    animalMeasurementsMock.mockResolvedValue({ rows: [], count: 0 })
  })

  it('explains empty results and disables CSV export', async () => {
    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    })
    render(
      <QueryClientProvider client={queryClient}>
        <AnimalMeasurements animalId="M1" />
      </QueryClientProvider>,
    )

    fireEvent.click(screen.getByText('Morris Water Maze (MWM)'))

    expect(
      await screen.findByText('No recorded observations are available for this animal.'),
    ).toBeVisible()
    expect(
      screen.getByRole('button', { name: 'Export this page (CSV)' }),
    ).toBeDisabled()
  })
})
