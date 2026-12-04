import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { TableBrowser } from './TableBrowser'

const { usePublicTablePageMock } = vi.hoisted(() => ({
  usePublicTablePageMock: vi.fn(),
}))

vi.mock('../data/tableBrowser', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../data/tableBrowser')>()),
  usePublicTablePage: usePublicTablePageMock,
}))

describe('TableBrowser', () => {
  it('opens the requested reviewed table and keeps selection in the route', () => {
    usePublicTablePageMock.mockReturnValue({
      isPending: true,
      isError: false,
    })
    render(
      <MemoryRouter
        initialEntries={['/database?view=tables&table=MWM']}
      >
        <Routes>
          <Route path="/database" element={<TableBrowser />} />
        </Routes>
      </MemoryRouter>,
    )

    const tablePicker = screen.getByRole('combobox', { name: 'Table' })
    expect(tablePicker).toHaveValue('MWM')
    fireEvent.change(tablePicker, { target: { value: 'NOR' } })
    expect(tablePicker).toHaveValue('NOR')
    expect(usePublicTablePageMock).toHaveBeenLastCalledWith(
      'NOR',
      1,
      25,
      '',
    )
  })
})
