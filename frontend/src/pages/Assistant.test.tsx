import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from '@testing-library/react'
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
    'I found 125 matching animals. Here is one example.\n\n- **Interactive MRI** available\n- [unsafe link](javascript:alert(1))\n\n<script>alert(1)</script>',
  conversation_id: 'conversation-1',
  animal_match_count: 125,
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
              { role: 'user', content: 'Find mice with available MRI' },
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

  it('reports the assistant unavailable if the backend still requires access', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(
        async () =>
          new Response(
            JSON.stringify({
              status: 'ok',
              assistant_access_required: true,
              providers: {
                openai_configured: true,
                neo4j_configured: true,
                supabase_publishable_key_configured: true,
              },
            }),
            { headers: { 'Content-Type': 'application/json' } },
          ),
      ),
    )
    renderSite()
    fireEvent.click(screen.getByRole('button', { name: 'AI Assistant' }))

    expect(await screen.findByText('Chat unavailable')).toBeInTheDocument()
  })

  it('keeps one conversation across pages and renders bounded research results', async () => {
    renderSite()
    fireEvent.click(screen.getByRole('button', { name: 'AI Assistant' }))

    expect(
      await screen.findByRole('heading', { name: 'AI Research Assistant' }),
    ).toBeInTheDocument()
    expect(await screen.findByText('Chat available')).toBeInTheDocument()
    expect(
      screen.queryByText(
        'Answers use available records; missing data are not inferred.',
      ),
    ).not.toBeInTheDocument()

    const input = screen.getByRole('textbox', {
      name: 'Ask about QIAL-DB data',
    })
    fireEvent.change(input, {
      target: { value: 'Find mice with available MRI' },
    })
    fireEvent.submit(input.closest('form')!)

    expect(
      await screen.findByText(
        'I found 125 matching animals. Here is one example.',
      ),
    ).toBeInTheDocument()
    expect(screen.getByText('APOE44')).toBeInTheDocument()
    expect(screen.getByText('Female')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'MOUSE-1' })).toBeInTheDocument()
    expect(screen.getByText('High-fat diet')).toBeInTheDocument()
    expect(screen.getByText('Alzheimers')).toBeInTheDocument()
    expect(screen.getByText('MWM: 3 recorded')).toBeInTheDocument()
    expect(screen.getByText('MRI available')).toBeInTheDocument()
    expect(
      screen.getByText(/125 matching animals · 1 representative example shown/),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('link', { name: 'Browse matching animals' }),
    ).toHaveAttribute('href', '/database?sex=Female')
    expect(
      screen.queryByText('Follow-up filters in effect'),
    ).not.toBeInTheDocument()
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
    expect(screen.queryByText(/Research references/)).not.toBeInTheDocument()
    expect(screen.queryByText('Supabase/MWM')).not.toBeInTheDocument()
    expect(screen.queryByText('animal:MOUSE-1')).not.toBeInTheDocument()
    expect(screen.queryByText('pca_results.json')).not.toBeInTheDocument()

    fireEvent.click(screen.getByRole('link', { name: 'Open Database' }))
    expect(
      await screen.findByRole('heading', { name: 'Database page' }),
    ).toBeInTheDocument()
    expect(
      screen.getByText('I found 125 matching animals. Here is one example.'),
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
      screen.getByText('I found 125 matching animals. Here is one example.'),
    ).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'New conversation' }))
    expect(
      screen.queryByText('I found 125 matching animals. Here is one example.'),
    ).not.toBeInTheDocument()
    expect(
      screen.getByRole('heading', {
        name: 'Find relevant mouse research records',
      }),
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

  it('shows mouse record discovery guidance and lets researchers edit suggested questions', async () => {
    renderSite()
    fireEvent.click(screen.getByRole('button', { name: 'AI Assistant' }))

    expect(
      await screen.findByRole('heading', {
        name: 'Find relevant mouse research records',
      }),
    ).toBeInTheDocument()
    expect(
      screen.getByText(
        'Use the AI Research Assistant to locate mice based on recorded genetic characteristics, diet, sex, imaging availability, behavioral assessments, and anatomical records.',
      ),
    ).toBeInTheDocument()
    expect(
      screen.queryByText(
        'The Assistant is designed to support research record discovery, not scientific interpretation or statistical analysis.',
      ),
    ).not.toBeInTheDocument()
    const availabilityNotice = document.querySelector(
      '.assistant-welcome .assistant-scientific-note',
    )
    expect(availabilityNotice).toHaveTextContent(
      'This AI Research Assistant is an academic prototype and is not maintained 24/7. Temporary service or database disruptions may occur. For assistance, please contact viola.thadtanone@duke.edu.',
    )
    expect(
      within(availabilityNotice as HTMLElement).getByRole('link', {
        name: 'viola.thadtanone@duke.edu',
      }),
    ).toHaveAttribute('href', 'mailto:viola.thadtanone@duke.edu')

    const input = await screen.findByRole('textbox', {
      name: 'Ask about QIAL-DB data',
    })

    const questions = [
      'Find APOE ε4 mice with a high-fat diet and available MRI.',
      'Which animals have both behavior and anatomy records?',
      'Find female APOE44 mice with available MRI scans.',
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
        .mock.calls.filter(([url]) => String(url).endsWith('/research/chat')),
    ).toHaveLength(0)
  })

  it('shows a live waiting state and prevents duplicate submissions', async () => {
    let resolveChat: ((response: Response) => void) | undefined
    const fetchMock = vi.fn(
      async (input: RequestInfo | URL, init?: RequestInit) => {
        if (String(input).endsWith('/health')) {
          return new Response(JSON.stringify({ status: 'ok' }), {
            headers: { 'Content-Type': 'application/json' },
          })
        }
        if (String(input).endsWith('/research/chat')) {
          return new Promise<Response>((resolve) => {
            resolveChat = resolve
            expect(init?.signal).toBeInstanceOf(AbortSignal)
          })
        }
        return new Response('Not found', { status: 404 })
      },
    )
    vi.stubGlobal('fetch', fetchMock)
    renderSite()
    fireEvent.click(screen.getByRole('button', { name: 'AI Assistant' }))
    const message = screen.getByRole('textbox', {
      name: 'Ask about QIAL-DB data',
    })
    fireEvent.change(message, { target: { value: 'Find female mice' } })
    const form = message.closest('form')!
    fireEvent.submit(form)
    fireEvent.submit(form)

    expect(screen.getByText('Searching research data...')).toBeInTheDocument()
    expect(
      screen.getByText(
        'Checking available records and imaging information. This may take a moment.',
      ),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('article', { name: 'Your message' }),
    ).toHaveTextContent('Find female mice')
    expect(screen.getByRole('button', { name: 'Send' })).toBeDisabled()
    expect(
      fetchMock.mock.calls.filter(([url]) =>
        String(url).endsWith('/research/chat'),
      ),
    ).toHaveLength(1)

    await act(async () => {
      resolveChat?.(
        new Response(JSON.stringify(chatResponse), {
          headers: { 'Content-Type': 'application/json' },
        }),
      )
    })
    expect(
      await screen.findByText(
        'I found 125 matching animals. Here is one example.',
      ),
    ).toBeInTheDocument()
    expect(
      screen.queryByText('Searching research data...'),
    ).not.toBeInTheDocument()
  })

  it('preserves specific HTTP request failures and removes the waiting state', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) =>
        String(input).endsWith('/health')
          ? new Response(JSON.stringify({ status: 'ok' }), {
              headers: { 'Content-Type': 'application/json' },
            })
          : new Response(
              JSON.stringify({
                detail: 'The service is temporarily unavailable.',
              }),
              { status: 503, headers: { 'Content-Type': 'application/json' } },
            ),
      ),
    )
    renderSite()
    fireEvent.click(screen.getByRole('button', { name: 'AI Assistant' }))
    const message = screen.getByRole('textbox', {
      name: 'Ask about QIAL-DB data',
    })
    fireEvent.change(message, { target: { value: 'Find female mice' } })
    fireEvent.submit(message.closest('form')!)

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent(
      'The research request failed (HTTP 503). The service is temporarily unavailable.',
    )
    expect(screen.getAllByRole('alert')).toHaveLength(1)
    expect(
      screen.getByRole('article', { name: 'Assistant response' }),
    ).toHaveTextContent('HTTP 503')
    expect(
      screen.queryByText('Searching research data...'),
    ).not.toBeInTheDocument()
  })

  it.each([
    [429, 'Rate limit exceeded.'],
    [422, 'The request is invalid.'],
  ])('preserves specific HTTP %i error details', async (status, detail) => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) =>
        String(input).endsWith('/health')
          ? new Response(JSON.stringify({ status: 'ok' }), {
              headers: { 'Content-Type': 'application/json' },
            })
          : new Response(JSON.stringify({ detail }), {
              status,
              headers: { 'Content-Type': 'application/json' },
            }),
      ),
    )
    renderSite()
    fireEvent.click(screen.getByRole('button', { name: 'AI Assistant' }))
    const message = screen.getByRole('textbox', {
      name: 'Ask about QIAL-DB data',
    })
    fireEvent.change(message, { target: { value: 'Find female mice' } })
    fireEvent.submit(message.closest('form')!)

    expect(await screen.findByRole('alert')).toHaveTextContent(
      `The research request failed (HTTP ${status}). ${detail}`,
    )
    expect(screen.getAllByRole('alert')).toHaveLength(1)
  })

  it('shows a single linked service-disruption message for connectivity failures', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        if (String(input).endsWith('/health')) {
          return new Response(JSON.stringify({ status: 'ok' }), {
            headers: { 'Content-Type': 'application/json' },
          })
        }
        throw new TypeError('Failed to fetch')
      }),
    )
    const consoleError = vi.spyOn(console, 'error').mockImplementation(() => {})
    renderSite()
    fireEvent.click(screen.getByRole('button', { name: 'AI Assistant' }))
    const message = screen.getByRole('textbox', {
      name: 'Ask about QIAL-DB data',
    })
    fireEvent.change(message, { target: { value: 'Find female mice' } })
    fireEvent.submit(message.closest('form')!)

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent(
      'The AI Research Assistant may be temporarily unavailable due to a service or database disruption. This is an academic prototype and is not maintained 24/7. Please try again later or contact viola.thadtanone@duke.edu for assistance.',
    )
    expect(
      within(alert).getByRole('link', {
        name: 'viola.thadtanone@duke.edu',
      }),
    ).toHaveAttribute('href', 'mailto:viola.thadtanone@duke.edu')
    expect(screen.getAllByRole('alert')).toHaveLength(1)
    expect(alert).not.toHaveTextContent('Failed to fetch')
    expect(screen.getAllByRole('article', { name: 'Assistant response' })).toHaveLength(1)
    expect(consoleError).toHaveBeenCalledWith(
      'Assistant request failed:',
      expect.objectContaining({ message: 'Failed to fetch' }),
    )
    consoleError.mockRestore()
  })

  it('shows a timeout instead of silently abandoning a slow request', async () => {
    vi.useFakeTimers()
    try {
      vi.stubGlobal(
        'fetch',
        vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
          if (String(input).endsWith('/health')) {
            return new Response(JSON.stringify({ status: 'ok' }), {
              headers: { 'Content-Type': 'application/json' },
            })
          }
          return new Promise<Response>((_resolve, reject) => {
            init?.signal?.addEventListener('abort', () => {
              reject(new DOMException('Aborted', 'AbortError'))
            })
          })
        }),
      )
      renderSite()
      fireEvent.click(screen.getByRole('button', { name: 'AI Assistant' }))
      const message = screen.getByRole('textbox', {
        name: 'Ask about QIAL-DB data',
      })
      fireEvent.change(message, { target: { value: 'Find female mice' } })
      fireEvent.submit(message.closest('form')!)

      await act(async () => {
        await vi.advanceTimersByTimeAsync(60_000)
      })

      expect(
        screen.getByRole('alert'),
      ).toHaveTextContent('The research request timed out. Please try again or narrow the question.')
      expect(screen.getAllByRole('alert')).toHaveLength(1)
      expect(
        screen.queryByText('Searching research data...'),
      ).not.toBeInTheDocument()
    } finally {
      vi.useRealTimers()
    }
  })

  it('does not present an unfiltered database link for unsupported MRI filters', async () => {
    const restrictedResponse = {
      ...chatResponse,
      active_filters: { sex: 'Female', selected_mri_only: true },
    }
    vi.stubGlobal(
      'fetch',
      vi.fn(
        async (input: RequestInfo | URL) =>
          new Response(
            JSON.stringify(
              String(input).endsWith('/health')
                ? { status: 'ok' }
                : restrictedResponse,
            ),
            { headers: { 'Content-Type': 'application/json' } },
          ),
      ),
    )
    renderSite()
    fireEvent.click(screen.getByRole('button', { name: 'AI Assistant' }))
    const message = screen.getByRole('textbox', {
      name: 'Ask about QIAL-DB data',
    })
    fireEvent.change(message, {
      target: { value: 'Find female mice with MRI' },
    })
    fireEvent.submit(message.closest('form')!)

    expect(
      await screen.findByText(
        /125 matching animals · 1 representative example shown/,
      ),
    ).toBeInTheDocument()
    expect(
      screen.queryByRole('link', { name: 'Browse matching animals' }),
    ).not.toBeInTheDocument()
  })

  it('distinguishes an available API from incomplete provider configuration', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(
        async (input: RequestInfo | URL) =>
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

    expect(await screen.findByText('Chat unavailable')).toBeInTheDocument()
  })

  it('shows a connecting status until required providers are confirmed', async () => {
    let resolveHealth: ((response: Response) => void) | undefined
    vi.stubGlobal(
      'fetch',
      vi.fn((input: RequestInfo | URL) => {
        if (String(input).endsWith('/health')) {
          return new Promise<Response>((resolve) => {
            resolveHealth = resolve
          })
        }
        return Promise.resolve(new Response('Not found', { status: 404 }))
      }),
    )
    renderSite()
    fireEvent.click(screen.getByRole('button', { name: 'AI Assistant' }))

    expect(screen.getByText('Connecting...')).toBeInTheDocument()
    resolveHealth?.(
      new Response(
        JSON.stringify({
          status: 'ok',
          providers: {
            openai_configured: true,
            neo4j_configured: true,
            supabase_publishable_key_configured: true,
          },
        }),
        { headers: { 'Content-Type': 'application/json' } },
      ),
    )
    expect(await screen.findByText('Chat available')).toBeInTheDocument()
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
      await screen.findByText('MRI recorded — interactive viewer unavailable'),
    ).toBeInTheDocument()
    expect(screen.queryByTestId('assistant-image-card')).not.toBeInTheDocument()
  })

  it('submits research questions without an access code', async () => {
    const chatOptions: RequestInit[] = []
    const fetchMock = vi.fn(
      async (input: RequestInfo | URL, init?: RequestInit) => {
        if (String(input).endsWith('/health')) {
          return new Response(
            JSON.stringify({
              status: 'ok',
              assistant_access_required: false,
              providers: {
                openai_configured: true,
                neo4j_configured: true,
                supabase_publishable_key_configured: true,
              },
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

    expect(await screen.findByText('Chat available')).toBeInTheDocument()
    expect(screen.queryByLabelText(/access code/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/access code/i)).not.toBeInTheDocument()
    const sendButton = screen.getByRole('button', { name: 'Send' })
    expect(sendButton).toBeDisabled()
    const message = screen.getByRole('textbox', {
      name: 'Ask about QIAL-DB data',
    })
    fireEvent.change(message, {
      target: { value: 'Find available MRI records' },
    })
    fireEvent.submit(message.closest('form')!)

    expect(
      await screen.findByText(
        'I found 125 matching animals. Here is one example.',
      ),
    ).toBeInTheDocument()
    const headers = new Headers(chatOptions[0]?.headers)
    expect(headers.has('Authorization')).toBe(false)
    expect(chatOptions[0]?.body).toContain('Find available MRI records')
  })

  it('explains when the hosted backend is not configured for public access', async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      if (String(input).endsWith('/health')) {
        return new Response(
          JSON.stringify({
            status: 'ok',
            assistant_access_required: false,
            providers: {
              openai_configured: true,
              neo4j_configured: true,
              supabase_publishable_key_configured: true,
            },
          }),
          { headers: { 'Content-Type': 'application/json' } },
        )
      }
      return new Response(
        JSON.stringify({
          detail: 'Authentication required.',
        }),
        { status: 401, headers: { 'Content-Type': 'application/json' } },
      )
    })
    vi.stubGlobal('fetch', fetchMock)
    renderSite()
    fireEvent.click(screen.getByRole('button', { name: 'AI Assistant' }))
    const message = screen.getByRole('textbox', {
      name: 'Ask about QIAL-DB data',
    })
    fireEvent.change(message, {
      target: { value: 'Find available MRI records' },
    })
    fireEvent.submit(message.closest('form')!)

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'The hosted Assistant is not available for public access.',
    )
    expect(
      screen.getByRole('article', { name: 'Assistant response' }),
    ).toHaveTextContent(
      'The hosted Assistant is not available for public access.',
    )
  })
})
