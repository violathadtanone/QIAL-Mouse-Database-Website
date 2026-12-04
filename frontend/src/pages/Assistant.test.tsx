import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { Link, MemoryRouter, Navigate, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { ImageRecord } from '../types/research'
import { SiteLayout } from '../components/SiteLayout'
import { useOpenAssistant } from '../components/AssistantContext'

vi.mock('../components/ImagingCard', () => ({
  ImagingCard: ({ image }: { image: ImageRecord }) => (
    <article data-testid="assistant-image-card">{image.img_source}</article>
  ),
}))

const image: ImageRecord = {
  image_id: 'image-selected',
  animal_id: 'MOUSE-1',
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
  study_id: 'study-1',
}

const outsideImage: ImageRecord = {
  ...image,
  image_id: 'image-outside',
  img_source: 'not-in-selected-collection',
}

const chatResponse = {
  answer:
    'One matching animal was found.\n\n- **Interactive MRI** available\n- [unsafe link](javascript:alert(1))\n\n<script>alert(1)</script>',
  conversation_id: 'conversation-1',
  active_filters: { sex: 'Female' },
  animal_cards: [
    {
      animal_id: 'MOUSE-1',
      genotype: 'APOE44',
      sex: 'Female',
      diet: 'High-fat diet',
      lifestyle: 'In Vivo',
      studies: [{ study_id: 'study-1', study_name: 'Alzheimers' }],
      measurement_counts: { MWM: 3 },
      mri_status: 'interactive_available' as const,
      selected_mri: [image],
      related_images: [image, outsideImage],
      source_id: 'animal:MOUSE-1',
    },
  ],
  table_results: [
    {
      table: 'MWM',
      columns: ['animal_id', 'trial'],
      rows: [{ animal_id: 'MOUSE-1', trial: 1 }],
      row_count: 1,
      truncated: false,
    },
  ],
  sources: [
    {
      kind: 'neo4j' as const,
      source_id: 'animal:MOUSE-1',
      label: 'Matched animal record',
    },
    {
      kind: 'supabase' as const,
      source_id: 'Supabase/MWM',
      label: 'Read-only MWM records',
    },
    {
      kind: 'analysis_artifact' as const,
      source_id: 'pca_results.json',
      label: 'Published pca_results artifact',
    },
  ],
  warnings: [],
}

function TestPage({ title }: { title: string }) {
  const openAssistant = useOpenAssistant()
  return (
    <section>
      <h1>{title}</h1>
      <button onClick={(event) => openAssistant(event.currentTarget)}>
        Ask the AI Research Assistant
      </button>
      <Link to="/database">Open Database</Link>
      <Link to="/">Home</Link>
      <Link to="/animals/MOUSE-1">Open animal record</Link>
    </section>
  )
}

function renderSite(initialEntries = ['/']) {
  return render(
    <MemoryRouter initialEntries={initialEntries}>
      <Routes>
        <Route element={<SiteLayout />}>
          <Route index element={<TestPage title="Home page" />} />
          <Route path="database" element={<TestPage title="Database page" />} />
          <Route
            path="animals/:animalId"
            element={<TestPage title="Animal record page" />}
          />
          <Route path="assistant" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </MemoryRouter>,
  )
}

describe('global research assistant panel', () => {
  beforeEach(() => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input)
        if (url.endsWith('/health')) {
          return new Response(
            JSON.stringify({
              status: 'ok',
              providers: {
                openai_configured: true,
                neo4j_configured: true,
                supabase_publishable_key_configured: true,
              },
            }),
            { headers: { 'Content-Type': 'application/json' } },
          )
        }
        if (url.endsWith('/research/chat')) {
          const body = JSON.parse(String(init?.body)) as {
            message: string
            conversation_id: string | null
            history: { role: string; content: string }[]
          }
          if (body.message === 'Only female mice') {
            expect(body.conversation_id).toBe('conversation-1')
            expect(body.history).toEqual([
              { role: 'user', content: 'Find mice with selected MRI' },
              { role: 'assistant', content: chatResponse.answer },
            ])
          }
          return new Response(JSON.stringify(chatResponse), {
            headers: { 'Content-Type': 'application/json' },
          })
        }
        return new Response('Not found', { status: 404 })
      }),
    )
  })

  it('keeps one conversation across pages and renders bounded research results', async () => {
    renderSite()
    fireEvent.click(screen.getByRole('button', { name: 'AI Assistant' }))

    expect(
      await screen.findByRole('heading', { name: 'AI Research Assistant' }),
    ).toBeInTheDocument()
    expect(
      await screen.findByText('Research API and providers configured'),
    ).toBeInTheDocument()

    const input = screen.getByRole('textbox', {
      name: 'Ask about QIAL-DB data',
    })
    fireEvent.change(input, {
      target: { value: 'Find mice with selected MRI' },
    })
    fireEvent.submit(input.closest('form')!)

    expect(
      await screen.findByText('One matching animal was found.'),
    ).toBeInTheDocument()
    expect(screen.getByText('APOE44')).toBeInTheDocument()
    expect(screen.getByText('Female')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'MOUSE-1' })).toBeInTheDocument()
    expect(screen.getByText('High-fat diet')).toBeInTheDocument()
    expect(screen.getByText('Alzheimers')).toBeInTheDocument()
    expect(screen.getByText('MWM: 3 recorded')).toBeInTheDocument()
    expect(screen.getByText('MRI available')).toBeInTheDocument()
    expect(
      screen.getByRole('link', { name: 'View Research Data' }),
    ).toHaveAttribute('href', '/animals/MOUSE-1?view=research')
    expect(screen.getByTestId('assistant-image-card')).toHaveTextContent(
      'N58361_fa',
    )
    expect(screen.getAllByTestId('assistant-image-card')).toHaveLength(1)
    expect(
      screen.getByRole('region', {
        name: 'Morris water maze research results table',
      }),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('link', { name: 'View Database Table' }),
    ).toHaveAttribute('href', '/database?view=tables&table=MWM')
    const assistantResponse = screen.getByRole('article', {
      name: 'Assistant response',
    })
    expect(screen.getByText('Interactive MRI').tagName).toBe('STRONG')
    expect(screen.getByText('unsafe link').tagName).toBe('SPAN')
    expect(
      screen.queryByRole('link', { name: 'unsafe link' }),
    ).not.toBeInTheDocument()
    expect(assistantResponse.querySelector('script')).toBeNull()
    fireEvent.click(screen.getByText('Research references (3)'))
    expect(
      screen.getByText('Recorded animal and study relationships'),
    ).toBeInTheDocument()
    expect(screen.queryByText('Supabase/MWM')).not.toBeInTheDocument()
    expect(screen.queryByText('animal:MOUSE-1')).not.toBeInTheDocument()
    expect(screen.queryByText('pca_results.json')).not.toBeInTheDocument()
    expect(
      screen.getByRole('link', { name: /View Data Visualization/ }),
    ).toHaveAttribute('href', '/analysis')

    fireEvent.click(screen.getByRole('link', { name: 'Open Database' }))
    expect(
      await screen.findByRole('heading', { name: 'Database page' }),
    ).toBeInTheDocument()
    expect(
      screen.getByText('One matching animal was found.'),
    ).toBeInTheDocument()

    fireEvent.click(screen.getByRole('link', { name: 'View Animal Record' }))
    expect(
      await screen.findByRole('heading', { name: 'Animal record page' }),
    ).toBeInTheDocument()
    fireEvent.click(
      screen.getByRole('button', { name: 'Close AI Research Assistant' }),
    )
    expect(document.getElementById('assistant-panel')).toHaveAttribute('hidden')

    fireEvent.click(screen.getByRole('button', { name: 'AI Assistant' }))
    expect(
      await screen.findByRole('heading', { name: 'AI Research Assistant' }),
    ).toBeInTheDocument()
    expect(
      screen.getByText('One matching animal was found.'),
    ).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'New conversation' }))
    expect(
      screen.queryByText('One matching animal was found.'),
    ).not.toBeInTheDocument()
    expect(
      screen.getByText('What would you like to explore?'),
    ).toBeInTheDocument()
  })

  it('opens the assistant from the legacy route instead of showing a separate page', async () => {
    renderSite(['/assistant'])
    expect(
      await screen.findByRole('heading', { name: 'Home page' }),
    ).toBeInTheDocument()
    expect(
      await screen.findByRole('heading', { name: 'AI Research Assistant' }),
    ).toBeInTheDocument()
    await waitFor(() => {
      expect(window.location.pathname).not.toBe('/assistant')
    })
  })

  it('lets researchers edit suggested questions without submitting them', async () => {
    renderSite()
    fireEvent.click(screen.getByRole('button', { name: 'AI Assistant' }))

    const input = await screen.findByRole('textbox', {
      name: 'Ask about QIAL-DB data',
    })
    const questions = [
      'Find APOE ε4 mice with a high-fat diet and available MRI.',
      'Which animals have both behavior and anatomy records?',
      'What genes differ between APOE44 and APOE33?',
    ]

    for (const question of questions) {
      fireEvent.click(screen.getByRole('button', { name: question }))
      expect(input).toHaveValue(question)
      expect(input).toHaveFocus()
      fireEvent.change(input, { target: { value: `${question} Edited` } })
      expect(input).toHaveValue(`${question} Edited`)
    }

    expect(
      vi
        .mocked(fetch)
        .mock.calls.filter(([url]) =>
          String(url).endsWith('/research/chat'),
        ),
    ).toHaveLength(0)
  })

  it('distinguishes an available API from incomplete provider configuration', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) =>
        new Response(
          JSON.stringify(
            String(input).endsWith('/health')
              ? {
                  status: 'ok',
                  providers: {
                    openai_configured: true,
                    neo4j_configured: false,
                    supabase_publishable_key_configured: true,
                  },
                }
              : chatResponse,
          ),
          { headers: { 'Content-Type': 'application/json' } },
        ),
      ),
    )
    renderSite()
    fireEvent.click(screen.getByRole('button', { name: 'AI Assistant' }))

    expect(
      await screen.findByText(
        'Research API available; provider configuration incomplete',
      ),
    ).toBeInTheDocument()
  })

  it('distinguishes recorded MRI from interactive MRI availability', async () => {
    const unavailableResponse = {
      ...chatResponse,
      animal_cards: chatResponse.animal_cards.map((animal) => ({
        ...animal,
        mri_status: 'viewer_unavailable' as const,
        selected_mri: [],
        related_images: [],
      })),
    }
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        return new Response(
          JSON.stringify(
            String(input).endsWith('/health')
              ? { status: 'ok' }
              : unavailableResponse,
          ),
          { headers: { 'Content-Type': 'application/json' } },
        )
      }),
    )
    renderSite()
    fireEvent.click(screen.getByRole('button', { name: 'AI Assistant' }))
    const message = screen.getByRole('textbox', {
      name: 'Ask about QIAL-DB data',
    })
    fireEvent.change(message, { target: { value: 'Find a female mouse' } })
    fireEvent.submit(message.closest('form')!)

    expect(
      await screen.findByText(
        'MRI recorded — interactive viewer unavailable',
      ),
    ).toBeInTheDocument()
    expect(screen.queryByTestId('assistant-image-card')).not.toBeInTheDocument()
  })

  it('keeps a temporary access code out of the request body', async () => {
    const chatOptions: RequestInit[] = []
    const fetchMock = vi.fn(
      async (input: RequestInfo | URL, init?: RequestInit) => {
        if (String(input).endsWith('/health')) {
          return new Response(
            JSON.stringify({
              status: 'ok',
              assistant_access_required: true,
            }),
            { headers: { 'Content-Type': 'application/json' } },
          )
        }
        if (String(input).endsWith('/research/chat') && init) {
          chatOptions.push(init)
        }
        return new Response(JSON.stringify(chatResponse), {
          headers: { 'Content-Type': 'application/json' },
        })
      },
    )
    vi.stubGlobal('fetch', fetchMock)
    renderSite()
    fireEvent.click(screen.getByRole('button', { name: 'AI Assistant' }))

    const accessCode = await screen.findByLabelText('Research access code')
    const sendButton = screen.getByRole('button', { name: 'Send' })
    expect(sendButton).toBeDisabled()
    fireEvent.change(accessCode, { target: { value: 'temporary-code' } })
    const message = screen.getByRole('textbox', {
      name: 'Ask about QIAL-DB data',
    })
    fireEvent.change(message, {
      target: { value: 'Find selected MRI records' },
    })
    fireEvent.submit(message.closest('form')!)

    expect(
      await screen.findByText('One matching animal was found.'),
    ).toBeInTheDocument()
    const headers = new Headers(chatOptions[0]?.headers)
    expect(headers.get('Authorization')).toBe('Bearer temporary-code')
    expect(String(chatOptions[0]?.body)).not.toContain('temporary-code')
  })
})
