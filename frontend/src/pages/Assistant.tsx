import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
} from 'react'
import { Link } from 'react-router-dom'
import ReactMarkdown from 'react-markdown'
import { ImagingCard } from '../components/ImagingCard'
import { Icon } from '../components/Icon'
import { selectedMRIRecords } from '../data/prototypeImaging'
import { publicTableConfigs } from '../data/tableBrowser'
import type {
  AssistantAnimalCard,
  AssistantMessage,
  AssistantResponse,
  AssistantSource,
  AssistantTableResult,
  ChatTurn,
} from '../types/assistant'

type ApiStatus =
  | 'checking'
  | 'available'
  | 'providers-unconfigured'
  | 'unavailable'
  | 'not-configured'

const configuredApiBase = import.meta.env.VITE_API_BASE_URL?.trim().replace(
  /\/+$/,
  '',
)
const apiBase = configuredApiBase || (import.meta.env.DEV ? '/api' : null)

function providersAreConfigured(payload: unknown): boolean {
  if (
    typeof payload !== 'object' ||
    payload === null ||
    !('providers' in payload)
  ) {
    return false
  }
  const providers = payload.providers
  return (
    typeof providers === 'object' &&
    providers !== null &&
    'openai_configured' in providers &&
    providers.openai_configured === true &&
    'neo4j_configured' in providers &&
    providers.neo4j_configured === true &&
    'supabase_publishable_key_configured' in providers &&
    providers.supabase_publishable_key_configured === true
  )
}

function isAssistantResponse(value: unknown): value is AssistantResponse {
  return (
    typeof value === 'object' &&
    value !== null &&
    'answer' in value &&
    typeof value.answer === 'string' &&
    'conversation_id' in value &&
    typeof value.conversation_id === 'string'
  )
}

function stringValue(value: unknown): string {
  if (value === null || value === undefined || value === '') {
    return 'Not recorded'
  }
  if (Array.isArray(value)) return value.map(stringValue).join(', ')
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

function mriStatusLabel(status: AssistantAnimalCard['mri_status']): string {
  switch (status) {
    case 'interactive_available':
      return 'MRI available'
    case 'viewer_unavailable':
      return 'MRI recorded — interactive viewer unavailable'
    case 'not_recorded':
      return 'No MRI recorded'
  }
}

function safeMarkdownUrl(value: string): string {
  const url = value.trim()
  if (url.startsWith('/') && !url.startsWith('//') && !url.includes('\\')) {
    return url
  }
  try {
    const protocol = new URL(url).protocol
    return ['http:', 'https:', 'mailto:'].includes(protocol) ? url : ''
  } catch {
    return ''
  }
}

function publicTableRoute(table: string): string | null {
  const spec = publicTableConfigs.find(
    (entry) => entry.table === table && entry.available,
  )
  return spec
    ? `/database?view=tables&table=${encodeURIComponent(spec.table)}`
    : null
}

function sourcePresentation(
  source: AssistantSource,
  response: AssistantResponse,
  hasAnimalCards: boolean,
): { description: string; action?: { label: string; to: string } } {
  switch (source.kind) {
    case 'neo4j':
      return {
        description: 'Recorded animal and study relationships',
        ...(!hasAnimalCards
          ? { action: { label: 'View Research Data', to: '/database' } }
          : {}),
      }
    case 'supabase': {
      const table = source.source_id.startsWith('Supabase/')
        ? source.source_id.slice('Supabase/'.length)
        : ''
      const spec = publicTableConfigs.find((entry) => entry.table === table)
      const alreadyShown = (response.table_results ?? []).some(
        (result) => result.table === table,
      )
      const route = publicTableRoute(table)
      return {
        description: spec ? `${spec.label} records` : 'Recorded research data',
        ...(!alreadyShown && route
          ? { action: { label: 'View Database Table', to: route } }
          : {}),
      }
    }
    case 'analysis_artifact':
      if (source.source_id === 'query_workbench.json') {
        return {
          description: 'Reviewed, precomputed research queries',
          action: {
            label: 'View Research Data',
            to: '/database?view=queries',
          },
        }
      }
      if (source.source_id === 'pca_results.json') {
        return {
          description: 'Exploratory principal component analysis',
          action: { label: 'View Data Visualization', to: '/analysis' },
        }
      }
      if (
        source.source_id === 'analysis_summary.json' ||
        source.source_id === 'graph_data.json'
      ) {
        return {
          description: 'Published research summary and data visualization',
          action: { label: 'View Data Visualization', to: '/analysis' },
        }
      }
      return { description: 'Published dataset coverage and limitations' }
    case 'document':
      if (source.source_id === 'verified-schema-catalog') {
        return {
          description: 'Verified database table guide',
          action: {
            label: 'View Database Table',
            to: '/database?view=tables',
          },
        }
      }
      return { description: source.label }
  }
}

function AssistantAnimalResult({ animal }: { animal: AssistantAnimalCard }) {
  const imageCandidates = useMemo(
    () =>
      [...(animal.selected_mri ?? []), ...(animal.related_images ?? [])].filter(
        (image, index, images) =>
          image.animal_id === animal.animal_id &&
          images.findIndex(
            (candidate) => candidate.image_id === image.image_id,
          ) === index,
      ),
    [animal],
  )
  const selectedImages = selectedMRIRecords(imageCandidates)
  const studies = (animal.studies ?? [])
    .map((study) => study.study_name ?? study.study_id)
    .filter((study): study is string => Boolean(study))
  const measurements = Object.entries(animal.measurement_counts ?? {}).filter(
    ([, count]) => count > 0,
  )

  return (
    <article className="assistant-animal-result">
      <header className="assistant-result-heading">
        <div>
          <span className="assistant-result-kind">Animal record</span>
          <h3>{animal.animal_id}</h3>
        </div>
        <div className="assistant-record-links">
          <Link
            className="assistant-record-link"
            to={`/animals/${encodeURIComponent(animal.animal_id)}`}
          >
            View Animal Record <span aria-hidden="true">→</span>
          </Link>
          {measurements.length > 0 && (
            <Link
              className="assistant-record-link"
              to={`/animals/${encodeURIComponent(animal.animal_id)}?view=research`}
            >
              View Research Data <span aria-hidden="true">→</span>
            </Link>
          )}
        </div>
      </header>
      <dl className="assistant-animal-characteristics">
        {[
          ['Genotype', animal.genotype],
          ['Sex', animal.sex],
          ['Diet', animal.diet],
          ['Lifestyle', animal.lifestyle],
          ['Recorded studies', studies.length ? studies.join(' · ') : null],
        ].map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{stringValue(value)}</dd>
          </div>
        ))}
      </dl>
      {measurements.length > 0 && (
        <details className="assistant-measurement-details">
          <summary>Available research measurements</summary>
          <ul>
            {measurements.map(([name, count]) => (
              <li key={name}>
                {name.replaceAll('_', ' ')}: {count.toLocaleString('en-US')}{' '}
                recorded
              </li>
            ))}
          </ul>
        </details>
      )}
      <p className="assistant-mri-status" data-mri-status={animal.mri_status}>
        <Icon name="layers" width="15" height="15" />
        {mriStatusLabel(animal.mri_status)}
      </p>
      {selectedImages.length > 0 && (
        <div className="assistant-mri-results">
          {selectedImages.map((image) => (
            <ImagingCard
              key={image.image_id}
              image={image}
              images={imageCandidates}
              recordLinkLabel="View Imaging Record"
              linkedTitle={false}
              linkedAnimal={false}
            />
          ))}
        </div>
      )}
    </article>
  )
}

function AssistantTableResult({ result }: { result: AssistantTableResult }) {
  const tableSpec = publicTableConfigs.find(
    (entry) => entry.table === result.table,
  )
  const tableTitle = tableSpec?.label ?? result.table
  const route = publicTableRoute(result.table)
  return (
    <section className="assistant-table-result">
      <header>
        <h3>{tableTitle}</h3>
        {result.row_count !== null && result.row_count !== undefined && (
          <span>{result.row_count.toLocaleString('en-US')} rows</span>
        )}
        {route && (
          <Link className="assistant-record-link" to={route}>
            View Database Table <span aria-hidden="true">→</span>
          </Link>
        )}
      </header>
      {result.note && <p>{result.note}</p>}
      <div
        className="assistant-table-scroll"
        role="region"
        tabIndex={0}
        aria-label={`${tableTitle} research results table`}
      >
        <table>
          <thead>
            <tr>
              {result.columns.map((column) => (
                <th scope="col" key={column}>
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {result.rows.map((row, rowIndex) => (
              <tr key={`${result.table}-${rowIndex}`}>
                {result.columns.map((column) => (
                  <td key={column}>{stringValue(row[column])}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {result.truncated && (
        <p className="assistant-table-limitation">
          Results are bounded; not all matching rows are shown.
        </p>
      )}
    </section>
  )
}

function AssistantResponseDetails({
  response,
}: {
  response: AssistantResponse
}) {
  const filters = Object.entries(response.active_filters ?? {}).filter(
    ([, value]) =>
      value !== null &&
      value !== undefined &&
      value !== '' &&
      !(Array.isArray(value) && value.length === 0),
  )

  return (
    <div className="assistant-response-details">
      {(response.animal_cards ?? []).map((animal) => (
        <AssistantAnimalResult key={animal.animal_id} animal={animal} />
      ))}
      {(response.table_results ?? []).map((result, index) => (
        <AssistantTableResult
          key={`${result.table}-${index}`}
          result={result}
        />
      ))}
      {filters.length > 0 && (
        <details className="assistant-source-detail">
          <summary>Follow-up filters in effect</summary>
          <ul>
            {filters.map(([name, value]) => (
              <li key={name}>
                {name.replaceAll('_', ' ')}: {stringValue(value)}
              </li>
            ))}
          </ul>
        </details>
      )}
      {(response.warnings ?? []).map((warning, index) => (
        <p className="assistant-warning" key={`${warning}-${index}`}>
          {warning}
        </p>
      ))}
      {(response.sources ?? []).length > 0 && (
        <details className="assistant-source-detail">
          <summary>
            Research references ({response.sources?.length ?? 0})
          </summary>
          <ul>
            {response.sources?.map((source, index) => {
              const presentation = sourcePresentation(
                source,
                response,
                (response.animal_cards ?? []).length > 0,
              )
              return (
                <li key={`${source.kind}-${index}`}>
                  <strong>{presentation.description}</strong>
                  {presentation.action && (
                    <>
                      {' '}
                      <Link to={presentation.action.to}>
                        {presentation.action.label} →
                      </Link>
                    </>
                  )}
                </li>
              )
            })}
          </ul>
        </details>
      )}
    </div>
  )
}

export function Assistant({
  open,
  onClose,
}: {
  open: boolean
  onClose: () => void
}) {
  const [apiStatus, setApiStatus] = useState<ApiStatus>(
    apiBase ? 'checking' : 'not-configured',
  )
  const [accessRequired, setAccessRequired] = useState(false)
  const [accessCode, setAccessCode] = useState('')
  const [messages, setMessages] = useState<AssistantMessage[]>([])
  const [conversationId, setConversationId] = useState<string | null>(null)
  const [draft, setDraft] = useState('')
  const [pending, setPending] = useState(false)
  const [expanded, setExpanded] = useState(false)
  const [requestError, setRequestError] = useState('')
  const closeButtonRef = useRef<HTMLButtonElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)
  const conversationRef = useRef<HTMLDivElement>(null)
  const controllerRef = useRef<AbortController | null>(null)
  const requestVersionRef = useRef(0)

  useEffect(() => {
    if (!apiBase) return
    const controller = new AbortController()
    const checkApi = async () => {
      try {
        const response = await fetch(`${apiBase}/health`, {
          signal: controller.signal,
        })
        const payload: unknown = response.ok ? await response.json() : null
        setAccessRequired(
          typeof payload === 'object' &&
            payload !== null &&
            'assistant_access_required' in payload &&
            payload.assistant_access_required === true,
        )
        setApiStatus(
          !response.ok
            ? 'unavailable'
            : providersAreConfigured(payload)
              ? 'available'
              : 'providers-unconfigured',
        )
      } catch {
        if (!controller.signal.aborted) setApiStatus('unavailable')
      }
    }
    void checkApi()
    const timer = window.setInterval(() => void checkApi(), 30_000)
    return () => {
      controller.abort()
      window.clearInterval(timer)
    }
  }, [])

  useEffect(() => {
    if (open) closeButtonRef.current?.focus()
  }, [open])

  useEffect(() => {
    if (conversationRef.current) {
      conversationRef.current.scrollTop = conversationRef.current.scrollHeight
    }
  }, [messages, pending])

  function startNewConversation() {
    requestVersionRef.current += 1
    controllerRef.current?.abort()
    controllerRef.current = null
    setPending(false)
    setRequestError('')
    setDraft('')
    setConversationId(null)
    setMessages([])
    inputRef.current?.focus()
  }

  async function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const message = draft.trim()
    if (
      !apiBase ||
      !message ||
      pending ||
      (accessRequired && !accessCode.trim())
    ) {
      return
    }

    const requestVersion = ++requestVersionRef.current
    const controller = new AbortController()
    controllerRef.current = controller
    const history: ChatTurn[] = messages
      .filter((item) => !item.isError)
      .map((item) => ({ role: item.role, content: item.content }))
      .slice(-8)
    setMessages((current) => [
      ...current,
      { id: `${Date.now()}-user`, role: 'user', content: message },
    ])
    setDraft('')
    setPending(true)
    setRequestError('')

    try {
      const response = await fetch(`${apiBase}/research/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(accessCode.trim()
            ? { Authorization: `Bearer ${accessCode.trim()}` }
            : {}),
        },
        body: JSON.stringify({
          message,
          conversation_id: conversationId,
          history,
        }),
        signal: controller.signal,
      })
      const responseText = await response.text()
      let payload: unknown
      try {
        payload = JSON.parse(responseText)
      } catch {
        throw new Error(
          `The research API returned an unreadable response (HTTP ${response.status}).`,
        )
      }
      if (!response.ok) {
        const detail =
          typeof payload === 'object' &&
          payload !== null &&
          'detail' in payload &&
          typeof payload.detail === 'string'
            ? ` ${payload.detail}`
            : ''
        throw new Error(
          `The research request failed (HTTP ${response.status}).${detail}`,
        )
      }
      if (!isAssistantResponse(payload)) {
        throw new Error('The research API returned an unexpected response.')
      }
      if (requestVersion !== requestVersionRef.current) return
      setConversationId(payload.conversation_id)
      setMessages((current) => [
        ...current,
        {
          id: `${Date.now()}-assistant`,
          role: 'assistant',
          content: payload.answer,
          response: payload,
        },
      ])
    } catch (error) {
      if (
        controller.signal.aborted ||
        requestVersion !== requestVersionRef.current
      ) {
        return
      }
      const message =
        error instanceof Error
          ? error.message
          : 'An unexpected error occurred while contacting the research API.'
      if (error instanceof TypeError) setApiStatus('unavailable')
      setRequestError(message)
      setMessages((current) => [
        ...current,
        {
          id: `${Date.now()}-assistant-error`,
          role: 'assistant',
          content: `I could not complete that request. ${message}`,
          isError: true,
        },
      ])
    } finally {
      if (requestVersion === requestVersionRef.current) {
        controllerRef.current = null
        setPending(false)
      }
    }
  }

  function onInputKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      event.currentTarget.form?.requestSubmit()
    }
  }

  const apiStatusText = {
    checking: 'Checking research API',
    available: 'Research API and providers configured',
    'providers-unconfigured':
      'Research API available; provider configuration incomplete',
    unavailable: 'Research API unavailable',
    'not-configured': 'Hosted AI not enabled',
  }[apiStatus]

  return (
    <aside
      id="assistant-panel"
      className={`assistant-panel${expanded ? ' is-expanded' : ''}`}
      hidden={!open}
      role="dialog"
      aria-modal="false"
      aria-labelledby="assistant-panel-title"
    >
      <header className="assistant-panel-header">
        <div className="assistant-panel-title">
          <span className="assistant-panel-mark">
            <Icon name="sparkle" width="19" height="19" />
          </span>
          <div>
            <h2 id="assistant-panel-title">AI Research Assistant</h2>
            <span
              className={`assistant-api-status is-${apiStatus}`}
              role="status"
            >
              <i aria-hidden="true" />
              {apiStatusText}
            </span>
          </div>
        </div>
        <div className="assistant-panel-header-actions">
          <button
            type="button"
            className="assistant-panel-action"
            onClick={startNewConversation}
          >
            New conversation
          </button>
          <button
            type="button"
            className="assistant-panel-action assistant-expand-button"
            aria-pressed={expanded}
            onClick={() => setExpanded((current) => !current)}
          >
            {expanded ? 'Compact' : 'Expand'}
          </button>
          <button
            ref={closeButtonRef}
            type="button"
            className="assistant-panel-close"
            aria-label="Close AI Research Assistant"
            onClick={onClose}
          >
            <Icon name="close" />
          </button>
        </div>
      </header>

      <div
        className="assistant-conversation"
        ref={conversationRef}
        aria-label="Conversation"
      >
        {messages.length === 0 ? (
          <div className="assistant-welcome">
            <span className="eyebrow">RESEARCH DISCOVERY</span>
            <h3>What would you like to explore?</h3>
            <p>
              Ask about recorded animal characteristics, imaging, behavior,
              anatomical measurements, gene comparisons, or analysis results.
            </p>
            {!apiBase && (
              <p
                id="assistant-hosted-notice"
                className="assistant-hosted-notice"
                role="status"
              >
                The AI Research Assistant is currently available in the
                development environment. Interactive AI-powered research
                discovery will be enabled in the full deployment.
              </p>
            )}
            {accessRequired && (
              <p className="assistant-access-notice">
                Enter the temporary access code shared by the QIAL team to
                submit a research question.
              </p>
            )}
            <ul>
              {[
                'Find APOE ε4 mice with a high-fat diet and available MRI.',
                'Which animals have both behavior and anatomy records?',
                'What genes differ between APOE44 and APOE33?',
              ].map((question) => (
                <li key={question}>
                  <button
                    className="assistant-suggestion"
                    type="button"
                    onClick={() => {
                      setDraft(question)
                      inputRef.current?.focus()
                    }}
                  >
                    {question}
                  </button>
                </li>
              ))}
            </ul>
            <p className="assistant-scientific-note">
              Answers use available records; missing data are not inferred.
            </p>
          </div>
        ) : (
          messages.map((message) => (
            <article
              className={`assistant-message is-${message.role}${message.isError ? ' has-error' : ''}`}
              key={message.id}
              aria-label={
                message.role === 'user' ? 'Your message' : 'Assistant response'
              }
            >
              {message.role === 'assistant' && !message.isError ? (
                <div className="assistant-message-text is-markdown">
                  <ReactMarkdown
                    skipHtml
                    urlTransform={safeMarkdownUrl}
                    components={{
                      a: ({ href, children }) =>
                        href ? <a href={href}>{children}</a> : <span>{children}</span>,
                      img: () => null,
                    }}
                  >
                    {message.content}
                  </ReactMarkdown>
                </div>
              ) : (
                <p className="assistant-message-text">{message.content}</p>
              )}
              {message.response && (
                <AssistantResponseDetails response={message.response} />
              )}
            </article>
          ))
        )}
        {pending && (
          <p className="assistant-pending" role="status">
            <span aria-hidden="true" /> Searching research records…
          </p>
        )}
        {requestError && (
          <p className="assistant-request-error" role="alert">
            Check the connection or try a narrower question.
          </p>
        )}
        <span className="assistant-scroll-anchor" />
      </div>

      <form
        className="assistant-composer"
        onSubmit={(event) => void sendMessage(event)}
      >
        <label className="sr-only" htmlFor="assistant-message">
          Ask about QIAL-DB data
        </label>
        <textarea
          id="assistant-message"
          ref={inputRef}
          value={draft}
          maxLength={4000}
          rows={2}
          placeholder={
            apiBase
              ? 'Ask a research question…'
              : 'Chat is not enabled in this static preview'
          }
          disabled={!apiBase}
          aria-describedby={!apiBase ? 'assistant-hosted-notice' : undefined}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={onInputKeyDown}
        />
        {accessRequired && (
          <label className="assistant-access-code">
            <span>Research access code</span>
            <input
              type="password"
              autoComplete="off"
              value={accessCode}
              onChange={(event) => setAccessCode(event.target.value)}
              placeholder="Enter the code shared by the QIAL team"
            />
          </label>
        )}
        <div className="assistant-composer-footer">
          <span>Enter to send · Shift+Enter for a new line</span>
          <button
            type="submit"
            className="assistant-send-button"
            disabled={
              !apiBase ||
              !draft.trim() ||
              pending ||
              (accessRequired && !accessCode.trim())
            }
          >
            Send <Icon name="arrow" width="16" height="16" />
          </button>
        </div>
      </form>
    </aside>
  )
}
