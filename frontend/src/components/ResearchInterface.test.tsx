import { fireEvent, render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ResearchImage } from './ResearchImage'
import { ResearchStats } from './ResearchStats'
import { StudyCards } from './StudyCards'
import { Assistant } from '../pages/Assistant'
import { SiteLayout } from './SiteLayout'
import { getOverview } from '../data/researchOverview'
import { getShowcaseImages } from '../data/imagingShowcase'
import { ResearchTerms } from './ResearchTerms'

vi.mock('../data/imagingShowcase', () => ({ getShowcaseImages: vi.fn() }))

vi.mock('../data/researchOverview', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../data/researchOverview')>()),
  getOverview: vi.fn(),
}))
function wrapper(ui: React.ReactNode) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>{ui}</MemoryRouter>
    </QueryClientProvider>,
  )
}
beforeEach(() => {
  vi.mocked(getOverview).mockReset()
  vi.mocked(getShowcaseImages).mockResolvedValue({})
})
describe('research interface states', () => {
  it('provides concise expandable biomedical definitions with reference links', () => {
    render(<ResearchTerms terms={['genotype', 'nifti', 'orientation']} />)
    const summary = screen.getByText('Research terminology')
    expect(summary.closest('details')).not.toHaveAttribute('open')
    fireEvent.click(summary)
    expect(screen.getByText('Genotype')).toBeInTheDocument()
    expect(screen.getByText(/gene is expressed/)).toBeInTheDocument()
    expect(
      screen.getByRole('link', { name: /Reference for Genotype/ }),
    ).toHaveAttribute(
      'href',
      'https://www.genome.gov/genetics-glossary/genotype',
    )
  })
  it('replaces a failed thumbnail with an accessible fallback', () => {
    render(
      <ResearchImage
        src="https://example.test/scan.webp"
        alt="Test research thumbnail"
      />,
    )
    fireEvent.error(screen.getByAltText('Test research thumbnail'))
    expect(
      screen.getByRole('img', { name: 'Research preview unavailable' }),
    ).toBeInTheDocument()
  })
  it('distinguishes imaging record counts from unique imaged animals', async () => {
    vi.mocked(getOverview).mockResolvedValue({
      animalCount: 1307,
      imageCount: 1167,
      selectedMRIRecordCount: 46,
      imagedAnimalCount: 491,
      studyCount: 3,
      studies: [],
    })
    wrapper(<ResearchStats />)
    expect(await screen.findByText('1,307')).toBeInTheDocument()
    expect(screen.getByText('46')).toBeInTheDocument()
    expect(screen.getByText('491')).toBeInTheDocument()
    expect(screen.getByText('Selected MRI records')).toBeInTheDocument()
    expect(screen.getByText('Animals with imaging')).toBeInTheDocument()
    expect(
      screen.getByText(
        /Selected collection from 1,167 full-catalog image records/,
      ),
    ).toBeInTheDocument()
    expect(
      screen.getByText(
        /Full research database; not only the selected MRI collection/,
      ),
    ).toBeInTheDocument()
  })
  it('shows loading statistics without invented zero counts', () => {
    vi.mocked(getOverview).mockImplementation(() => new Promise(() => {}))
    wrapper(<ResearchStats />)
    expect(screen.getByRole('status')).toHaveTextContent(
      'Loading live research statistics',
    )
    expect(screen.queryByText('0')).not.toBeInTheDocument()
  })
  it('offers retry after a data error', async () => {
    vi.mocked(getOverview).mockRejectedValue(
      new Error('Connection interrupted'),
    )
    wrapper(<ResearchStats />)
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Connection interrupted',
    )
    vi.mocked(getOverview).mockResolvedValue({
      animalCount: 9,
      imageCount: 5,
      selectedMRIRecordCount: 1,
      imagedAnimalCount: 4,
      studyCount: 1,
      studies: [],
    })
    fireEvent.click(screen.getByRole('button', { name: /Try again/ }))
    expect(await screen.findByText('9')).toBeInTheDocument()
  })
  it('handles an empty study list', async () => {
    vi.mocked(getOverview).mockResolvedValue({
      animalCount: 0,
      imageCount: 0,
      selectedMRIRecordCount: 0,
      imagedAnimalCount: 0,
      studyCount: 0,
      studies: [],
    })
    wrapper(<StudyCards overview />)
    expect(
      await screen.findByText('No research studies are available yet.'),
    ).toBeInTheDocument()
  })
  it('renders the interactive assistant prompt and conversation controls', () => {
    wrapper(<Assistant open onClose={vi.fn()} />)
    expect(
      screen.getByRole('heading', { name: 'AI Research Assistant' }),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('textbox', { name: 'Ask about QIAL-DB data' }),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: 'New conversation' }),
    ).toBeInTheDocument()
  })
  it('opens navigation and closes it with Escape, returning keyboard focus', () => {
    wrapper(<SiteLayout />)
    fireEvent.click(screen.getByRole('button', { name: 'Open navigation' }))
    expect(
      screen.getByRole('button', { name: 'Close navigation' }),
    ).toHaveAttribute('aria-expanded', 'true')
    fireEvent.keyDown(window, { key: 'Escape' })
    expect(
      screen.getByRole('button', { name: 'Open navigation' }),
    ).toHaveFocus()
    expect(
      screen.getByRole('button', { name: 'Open navigation' }),
    ).toHaveAttribute('aria-expanded', 'false')
  })
})
