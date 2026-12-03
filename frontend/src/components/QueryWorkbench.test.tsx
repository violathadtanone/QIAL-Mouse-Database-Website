import { fireEvent, render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { QueryWorkbench } from './QueryWorkbench'

const workbenchData = {
  generatedAt: '2026-12-03T00:00:00Z',
  executionMode: 'Saved SQL was executed locally over the bounded snapshot; results are precomputed, not live.',
  parameterNote: 'Parameters filter result rows only.',
  queries: [{
    id: 'animal_characteristics',
    title: 'Animal characteristics',
    sql: 'SELECT animal_id, genotype FROM Animal',
    resultRowCount: 2,
    resultTruncated: false,
    minimumCountField: 'animal_count',
    searchParameter: { name: 'Search text', type: 'text' as const },
    minimumCountParameter: { name: 'Minimum count', type: 'number' as const },
    resultRows: [
      { genotype: 'APOE44', animal_count: 2 },
      { genotype: 'Wild type', animal_count: 5 },
    ],
  }],
}

function renderWorkbench() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(<QueryClientProvider client={client}><QueryWorkbench /></QueryClientProvider>)
}

afterEach(() => vi.unstubAllGlobals())

describe('saved SQL workbench', () => {
  it('filters only bounded precomputed results with the typed parameters', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      json: async () => workbenchData,
    }))
    renderWorkbench()

    expect(await screen.findByText(/precomputed, not live/i)).toBeInTheDocument()
    fireEvent.click(screen.getByText('Inspect SQL template'))
    expect(screen.getByText('SELECT animal_id, genotype FROM Animal')).toBeInTheDocument()

    fireEvent.change(screen.getByRole('searchbox', { name: 'Search text' }), { target: { value: 'APOE' } })
    fireEvent.change(screen.getByRole('spinbutton', { name: 'Minimum count' }), { target: { value: '2' } })
    fireEvent.click(screen.getByRole('button', { name: 'Retrieve saved result' }))

    expect(screen.getByText('APOE44')).toBeInTheDocument()
    expect(screen.queryByText('Wild type')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Export result CSV' })).toBeEnabled()
  })

  it('reports an empty result when the threshold excludes all rows', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: true,
      json: async () => workbenchData,
    }))
    renderWorkbench()

    await screen.findByText(/precomputed, not live/i)
    fireEvent.change(screen.getByRole('spinbutton', { name: 'Minimum count' }), { target: { value: '6' } })
    fireEvent.click(screen.getByRole('button', { name: 'Retrieve saved result' }))

    expect(screen.getByText('No saved rows match')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Export result CSV' })).toBeDisabled()
  })
})
